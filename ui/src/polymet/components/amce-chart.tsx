import { useMemo } from "react";

interface AMCEDataPoint {
  attribute: string;
  value: number;
  confidenceInterval?: [number, number];
}

interface AMCEChartProps {
  data: AMCEDataPoint[];
  title?: string;
  height?: number;
}

export function AMCEChart({ data, title, height = 400 }: AMCEChartProps) {
  const chartDimensions = useMemo(() => {
    const padding = { top: 20, right: 40, bottom: 40, left: 200 };
    const width = 800;
    const chartHeight = height - padding.top - padding.bottom;
    const chartWidth = width - padding.left - padding.right;

    return { padding, width, chartHeight, chartWidth, height };
  }, [height]);

  const { padding, width, chartHeight, chartWidth } = chartDimensions;

  // Calculate scales
  const yScale = (index: number) => {
    const spacing = chartHeight / (data.length + 1);
    return padding.top + spacing * (index + 1);
  };

  const xScale = (value: number) => {
    // Scale from -1 to 1
    return padding.left + ((value + 1) / 2) * chartWidth;
  };

  const zeroX = xScale(0);

  return (
    <div className="w-full">
      {title && <h3 className="text-lg font-semibold mb-4">{title}</h3>}
      <div className="bg-card border border-border rounded-lg p-6 overflow-x-auto">
        <svg width={width} height={height} className="w-full">
          {/* Zero line */}
          <line
            x1={zeroX}
            y1={padding.top}
            x2={zeroX}
            y2={height - padding.bottom}
            stroke="hsl(var(--border))"
            strokeWidth="2"
            strokeDasharray="4 4"
          />

          {/* X-axis */}
          <line
            x1={padding.left}
            y1={height - padding.bottom}
            x2={width - padding.right}
            y2={height - padding.bottom}
            stroke="hsl(var(--border))"
            strokeWidth="1"
          />

          {/* X-axis labels */}
          {[-1, -0.5, 0, 0.5, 1].map((value) => (
            <g key={value}>
              <line
                x1={xScale(value)}
                y1={height - padding.bottom}
                x2={xScale(value)}
                y2={height - padding.bottom + 5}
                stroke="hsl(var(--border))"
                strokeWidth="1"
              />

              <text
                x={xScale(value)}
                y={height - padding.bottom + 20}
                textAnchor="middle"
                className="text-xs fill-muted-foreground"
              >
                {value.toFixed(1)}
              </text>
            </g>
          ))}

          {/* X-axis title */}
          <text
            x={padding.left + chartWidth / 2}
            y={height - 5}
            textAnchor="middle"
            className="text-sm fill-foreground font-medium"
          >
            Average Marginal Component Effect
          </text>

          {/* Data points and labels */}
          {data.map((point, index) => {
            const y = yScale(index);
            const x = xScale(point.value);
            const isPositive = point.value > 0;

            return (
              <g key={point.attribute}>
                {/* Attribute label */}
                <text
                  x={padding.left - 10}
                  y={y}
                  textAnchor="end"
                  dominantBaseline="middle"
                  className="text-sm fill-foreground"
                >
                  {point.attribute}
                </text>

                {/* Confidence interval line */}
                {point.confidenceInterval && (
                  <line
                    x1={xScale(point.confidenceInterval[0])}
                    y1={y}
                    x2={xScale(point.confidenceInterval[1])}
                    y2={y}
                    stroke="hsl(var(--muted-foreground))"
                    strokeWidth="2"
                  />
                )}

                {/* Point */}
                <circle
                  cx={x}
                  cy={y}
                  r="6"
                  fill={
                    isPositive
                      ? "hsl(var(--primary))"
                      : "hsl(var(--destructive))"
                  }
                  stroke="hsl(var(--background))"
                  strokeWidth="2"
                />

                {/* Value label */}
                <text
                  x={x + (isPositive ? 15 : -15)}
                  y={y}
                  textAnchor={isPositive ? "start" : "end"}
                  dominantBaseline="middle"
                  className="text-xs fill-muted-foreground font-medium"
                >
                  {point.value.toFixed(3)}
                </text>
              </g>
            );
          })}
        </svg>

        <div className="mt-4 flex items-center justify-center gap-6 text-sm text-muted-foreground">
          <div className="flex items-center gap-2">
            <div className="w-3 h-3 rounded-full bg-primary"></div>
            <span>Positive effect</span>
          </div>
          <div className="flex items-center gap-2">
            <div className="w-3 h-3 rounded-full bg-destructive"></div>
            <span>Negative effect</span>
          </div>
        </div>
      </div>
    </div>
  );
}
