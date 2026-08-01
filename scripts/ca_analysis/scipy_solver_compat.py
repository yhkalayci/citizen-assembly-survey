"""Small SciPy/HiGHS solver surface for the released LEXIMIN source.

Flanigan et al.'s 2021 replication calls a narrow subset of ``python-mip``
and ``gurobipy``.  This module supplies that same modeling surface using
``scipy.optimize.milp`` (HiGHS) for committee generation and
``scipy.optimize.linprog`` for the continuous programs.  The LEXIMIN control
flow remains in the byte-verified released source; this is only a backend.
"""

from __future__ import annotations

from types import SimpleNamespace

import numpy as np
from scipy.optimize import Bounds, LinearConstraint, linprog, milp
from scipy.sparse import csr_matrix, vstack


MINIMIZE = "MIN"
MAXIMIZE = "MAX"
CONTINUOUS = "C"
INTEGER = "I"
BINARY = "B"
OPTIMAL = 0
INFEASIBLE = 2


class _Constraint:
    def __init__(self, expression: "_Expression", lower: float, upper: float):
        self.expression = expression
        self.lower = lower
        self.upper = upper


class _Expression:
    def __init__(self, model: "Model", coefficients=None, constant: float = 0.0):
        self.model = model
        self.coefficients = dict(coefficients or {})
        self.constant = float(constant)

    def _coerce(self, other) -> "_Expression":
        if isinstance(other, _Expression):
            if other.model is not self.model:
                raise ValueError("Cannot combine expressions from different models")
            return other
        if np.isscalar(other):
            return _Expression(self.model, constant=float(other))
        raise TypeError(f"Unsupported linear-expression operand: {type(other)!r}")

    def __add__(self, other):
        other = self._coerce(other)
        coefficients = self.coefficients.copy()
        for index, value in other.coefficients.items():
            coefficients[index] = coefficients.get(index, 0.0) + value
        return _Expression(self.model, coefficients, self.constant + other.constant)

    def __radd__(self, other):
        return self + other

    def __neg__(self):
        return _Expression(
            self.model,
            {index: -value for index, value in self.coefficients.items()},
            -self.constant,
        )

    def __sub__(self, other):
        return self + (-self._coerce(other))

    def __rsub__(self, other):
        return self._coerce(other) - self

    def __mul__(self, scalar):
        if not np.isscalar(scalar):
            return NotImplemented
        scalar = float(scalar)
        return _Expression(
            self.model,
            {index: scalar * value for index, value in self.coefficients.items()},
            scalar * self.constant,
        )

    def __rmul__(self, scalar):
        return self * scalar

    def __le__(self, other):
        return _Constraint(self - other, -np.inf, 0.0)

    def __ge__(self, other):
        return _Constraint(self - other, 0.0, np.inf)

    def __eq__(self, other):
        return _Constraint(self - other, 0.0, 0.0)


class Var(_Expression):
    def __init__(self, model: "Model", index: int):
        super().__init__(model, {index: 1.0})
        self.index = index

    @property
    def x(self) -> float:
        if self.model._solution is None:
            raise RuntimeError("Variable has no optimized value")
        return float(self.model._solution[self.index])


class _Params:
    def __init__(self):
        self.OutputFlag = 0


class Model:
    def __init__(self, name: str = "", sense: str = MINIMIZE, solver_name=None):
        del name, solver_name
        self.sense = sense
        self._variables: list[Var] = []
        self._types: list[str] = []
        self._lower_bounds: list[float] = []
        self._upper_bounds: list[float] = []
        self._constraints: list[_Constraint] = []
        self._objective = _Expression(self)
        self._solution: np.ndarray | None = None
        self._objective_value: float | None = None
        self.status = None
        self.Params = _Params()
        self._barrier_without_crossover = False

    @property
    def verbose(self):
        return self.Params.OutputFlag

    @verbose.setter
    def verbose(self, value):
        self.Params.OutputFlag = int(bool(value))

    def add_var(self, var_type=CONTINUOUS, lb=0.0):
        index = len(self._variables)
        variable = Var(self, index)
        self._variables.append(variable)
        self._types.append(var_type)
        self._lower_bounds.append(float(lb))
        self._upper_bounds.append(1.0 if var_type == BINARY else np.inf)
        return variable

    def addVar(self, vtype=CONTINUOUS, lb=0.0):
        return self.add_var(vtype, lb)

    def add_constr(self, constraint):
        if not isinstance(constraint, _Constraint):
            raise TypeError("Expected a linear comparison")
        self._constraints.append(constraint)
        return constraint

    def addConstr(self, constraint):
        return self.add_constr(constraint)

    @property
    def objective(self):
        return self._objective

    @objective.setter
    def objective(self, expression):
        self._objective = self._as_expression(expression)

    def setObjective(self, expression, sense=MINIMIZE):
        self._objective = self._as_expression(expression)
        self.sense = sense

    def setParam(self, name, value):
        if name == "OutputFlag":
            self.Params.OutputFlag = int(bool(value))
        elif name == "Method" and value == 2:
            self._barrier_without_crossover = True
        elif name == "Crossover" and value == 0:
            self._barrier_without_crossover = True

    def _as_expression(self, value):
        if isinstance(value, _Expression):
            return value
        if np.isscalar(value):
            return _Expression(self, constant=float(value))
        raise TypeError(f"Expected linear expression, got {type(value)!r}")

    def _matrix(self):
        rows, columns, values = [], [], []
        lower, upper = [], []
        for row, constraint in enumerate(self._constraints):
            for column, value in constraint.expression.coefficients.items():
                rows.append(row)
                columns.append(column)
                values.append(value)
            lower.append(constraint.lower - constraint.expression.constant)
            upper.append(constraint.upper - constraint.expression.constant)
        matrix = csr_matrix(
            (values, (rows, columns)),
            shape=(len(self._constraints), len(self._variables)),
            dtype=float,
        )
        return matrix, np.asarray(lower), np.asarray(upper)

    def optimize(self):
        size = len(self._variables)
        coefficients = np.zeros(size)
        for index, value in self._objective.coefficients.items():
            coefficients[index] = value
        minimized = -coefficients if self.sense == MAXIMIZE else coefficients
        matrix, lower, upper = self._matrix()
        integrality = np.asarray([kind in (BINARY, INTEGER) for kind in self._types], dtype=int)
        bounds = Bounds(self._lower_bounds, self._upper_bounds)

        if integrality.any():
            constraints = LinearConstraint(matrix, lower, upper) if len(lower) else None
            result = milp(
                minimized,
                integrality=integrality,
                bounds=bounds,
                constraints=constraints,
                options={"disp": bool(self.Params.OutputFlag)},
            )
        else:
            equal = np.isfinite(lower) & np.isfinite(upper) & np.isclose(lower, upper)
            upper_only = np.isfinite(upper) & ~equal
            lower_only = np.isfinite(lower) & ~equal
            a_ub_parts, b_ub_parts = [], []
            if upper_only.any():
                a_ub_parts.append(matrix[upper_only])
                b_ub_parts.append(upper[upper_only])
            if lower_only.any():
                a_ub_parts.append(-matrix[lower_only])
                b_ub_parts.append(-lower[lower_only])
            a_ub = vstack(a_ub_parts, format="csr") if a_ub_parts else None
            b_ub = np.concatenate(b_ub_parts) if b_ub_parts else None
            a_eq = matrix[equal] if equal.any() else None
            b_eq = lower[equal] if equal.any() else None
            variable_bounds = list(zip(self._lower_bounds, self._upper_bounds))
            # The released implementation requests barrier without crossover for
            # the dual so that an inner optimal solution fixes more probabilities.
            # SciPy's legacy primal-dual interior-point solver provides that
            # behavior; HiGHS handles the remaining continuous programs.
            method = "interior-point" if self._barrier_without_crossover else "highs"
            options = {"disp": bool(self.Params.OutputFlag)}
            if method == "interior-point":
                options.update({"sparse": True, "tol": 1e-9})
            result = linprog(
                minimized,
                A_ub=a_ub,
                b_ub=b_ub,
                A_eq=a_eq,
                b_eq=b_eq,
                bounds=variable_bounds,
                method=method,
                options=options,
            )

        if result.success:
            self.status = OPTIMAL
            self._solution = np.asarray(result.x)
            # Avoid platform BLAS warnings from multiplying exact zeros by
            # denormalized multiplicative-weights coefficients.
            selected = np.flatnonzero(self._solution)
            self._objective_value = float(
                sum(coefficients[index] * self._solution[index] for index in selected)
                + self._objective.constant
            )
        else:
            self.status = INFEASIBLE if result.status == 2 else result.status
            self._solution = None
            self._objective_value = None
        return self.status

    @property
    def objective_value(self):
        return self._objective_value

    @property
    def ObjVal(self):
        return self._objective_value

    @property
    def objVal(self):
        return self._objective_value


def xsum(values):
    values = list(values)
    if not values:
        return 0.0
    result = values[0]
    for value in values[1:]:
        result = result + value
    return result


def setParam(name, value):
    del name, value


class _GRB:
    CONTINUOUS = CONTINUOUS
    INTEGER = INTEGER
    BINARY = BINARY
    MINIMIZE = MINIMIZE
    MAXIMIZE = MAXIMIZE
    OPTIMAL = OPTIMAL
    INFEASIBLE = INFEASIBLE


class _OptimizationStatus:
    OPTIMAL = OPTIMAL
    INFEASIBLE = INFEASIBLE


GRB = _GRB()
OptimizationStatus = _OptimizationStatus()
quicksum = xsum

# Runtime type annotations in the released Python 3.7 source refer to these.
entities = SimpleNamespace(Var=Var)
model = SimpleNamespace(Model=Model)


def module_facade():
    """Return a module-like object accepted as both ``mip`` and ``gurobipy``."""
    return SimpleNamespace(
        Model=Model,
        Var=Var,
        GRB=GRB,
        OptimizationStatus=OptimizationStatus,
        MINIMIZE=MINIMIZE,
        MAXIMIZE=MAXIMIZE,
        CONTINUOUS=CONTINUOUS,
        INTEGER=INTEGER,
        BINARY=BINARY,
        xsum=xsum,
        quicksum=quicksum,
        setParam=setParam,
        entities=entities,
        model=model,
    )
