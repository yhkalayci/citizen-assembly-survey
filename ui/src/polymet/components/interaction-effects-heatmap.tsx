import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";

interface InteractionEffect {
  attribute1: string;
  attribute2: string;
  effect: number;
}

interface InteractionEffectsHeatmapProps {
  data: InteractionEffect[];
  title?: string;
}

export function InteractionEffectsHeatmap({
  data,
  title = "Attribute Interaction Effects",
}: InteractionEffectsHeatmapProps) {
  // Get unique attributes
  const attributes = Array.from(
    new Set(data.flatMap((d) => [d.attribute1, d.attribute2]))
  );

  // Create matrix
  const matrix: { [key: string]: { [key: string]: number } } = {};
  attributes.forEach((attr1) => {
    matrix[attr1] = {};
    attributes.forEach((attr2) => {
      const interaction = data.find(
        (d) =>
          (d.attribute1 === attr1 && d.attribute2 === attr2) ||
          (d.attribute1 === attr2 && d.attribute2 === attr1)
      );
      matrix[attr1][attr2] = interaction?.effect || 0;
    });
  });

  // Get min and max for color scaling
  const allValues = data.map((d) => d.effect);
  const minValue = Math.min(...allValues);
  const maxValue = Math.max(...allValues);

  const getColor = (value: number) => {
    if (value === 0) return "hsl(var(--muted))";

    const normalized = (value - minValue) / (maxValue - minValue);

    if (value > 0) {
      // Positive effects: light to dark primary
      return `hsl(var(--primary) / ${0.2 + normalized * 0.8})`;
    } else {
      // Negative effects: light to dark destructive
      return `hsl(var(--destructive) / ${0.2 + Math.abs(normalized) * 0.8})`;
    }
  };

  const cellSize = 80;
  const labelWidth = 120;

  return (
    <Card>
      <CardHeader>
        <CardTitle>{title}</CardTitle>
        <CardDescription>
          Shows how combinations of demographic attributes interact to influence
          representation preferences
        </CardDescription>
      </CardHeader>
      <CardContent>
        <div className="overflow-x-auto">
          <div className="inline-block min-w-full">
            {/* Heatmap */}
            <div className="flex">
              {/* Row labels */}
              <div className="flex flex-col" style={{ width: labelWidth }}>
                <div style={{ height: cellSize }} /> {/* Empty corner */}
                {attributes.map((attr, i) => (
                  <div
                    key={i}
                    className="flex items-center justify-end pr-3 text-sm font-medium border-r border-border"
                    style={{ height: cellSize }}
                  >
                    {attr}
                  </div>
                ))}
              </div>

              {/* Grid */}
              <div className="flex-1">
                {/* Column labels */}
                <div className="flex" style={{ height: cellSize }}>
                  {attributes.map((attr, i) => (
                    <div
                      key={i}
                      className="flex items-end justify-center pb-2 text-sm font-medium border-b border-border"
                      style={{ width: cellSize }}
                    >
                      <div className="transform -rotate-45 origin-bottom-left whitespace-nowrap">
                        {attr}
                      </div>
                    </div>
                  ))}
                </div>

                {/* Cells */}
                {attributes.map((attr1, i) => (
                  <div key={i} className="flex">
                    {attributes.map((attr2, j) => {
                      const value = matrix[attr1][attr2];
                      const isMainDiagonal = attr1 === attr2;

                      return (
                        <div
                          key={j}
                          className="flex items-center justify-center text-xs font-medium border border-border relative group"
                          style={{
                            width: cellSize,
                            height: cellSize,
                            backgroundColor: isMainDiagonal
                              ? "hsl(var(--muted))"
                              : getColor(value),
                          }}
                        >
                          {!isMainDiagonal && (
                            <>
                              <span
                                className={
                                  value > 0
                                    ? "text-primary-foreground"
                                    : value < 0
                                      ? "text-destructive-foreground"
                                      : ""
                                }
                              >
                                {value.toFixed(2)}
                              </span>
                              {/* Tooltip */}
                              <div className="absolute bottom-full left-1/2 transform -translate-x-1/2 mb-2 px-3 py-2 bg-popover text-popover-foreground text-xs rounded-lg shadow-lg opacity-0 group-hover:opacity-100 transition-opacity pointer-events-none z-10 whitespace-nowrap border border-border">
                                {attr1} × {attr2}: {value > 0 ? "+" : ""}
                                {value.toFixed(3)}
                              </div>
                            </>
                          )}
                        </div>
                      );
                    })}
                  </div>
                ))}
              </div>
            </div>

            {/* Legend */}
            <div className="mt-6 flex items-center justify-center gap-6">
              <div className="flex items-center gap-2">
                <div
                  className="w-4 h-4 rounded"
                  style={{ backgroundColor: "hsl(var(--destructive) / 0.8)" }}
                />

                <span className="text-sm text-muted-foreground">
                  Strong Negative
                </span>
              </div>
              <div className="flex items-center gap-2">
                <div className="w-4 h-4 rounded bg-muted" />

                <span className="text-sm text-muted-foreground">No Effect</span>
              </div>
              <div className="flex items-center gap-2">
                <div
                  className="w-4 h-4 rounded"
                  style={{ backgroundColor: "hsl(var(--primary) / 0.8)" }}
                />

                <span className="text-sm text-muted-foreground">
                  Strong Positive
                </span>
              </div>
            </div>
          </div>
        </div>
      </CardContent>
    </Card>
  );
}
