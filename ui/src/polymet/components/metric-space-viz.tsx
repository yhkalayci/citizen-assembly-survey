import { useState, useMemo } from "react";
import { Button } from "@/components/ui/button";
import { Candidate } from "@/polymet/data/survey-data";

interface MetricSpacePoint {
  id: string;
  x: number;
  y: number;
  label: string;
  attributes: Record<string, string>;
}

interface MetricSpaceVizProps {
  points: MetricSpacePoint[];
  width?: number;
  height?: number;
  onPointSelect?: (point: MetricSpacePoint) => void;
}

export function MetricSpaceViz({
  points,
  width = 600,
  height = 500,
  onPointSelect,
}: MetricSpaceVizProps) {
  const [selectedPoint, setSelectedPoint] = useState<MetricSpacePoint | null>(
    null
  );
  const [hoveredPoint, setHoveredPoint] = useState<MetricSpacePoint | null>(
    null
  );

  const { xScale, yScale, xMin, xMax, yMin, yMax } = useMemo(() => {
    const padding = 60;
    const xValues = points.map((p) => p.x);
    const yValues = points.map((p) => p.y);

    const xMin = Math.min(...xValues);
    const xMax = Math.max(...xValues);
    const yMin = Math.min(...yValues);
    const yMax = Math.max(...yValues);

    const xRange = xMax - xMin || 1;
    const yRange = yMax - yMin || 1;

    const xScale = (x: number) =>
      padding + ((x - xMin) / xRange) * (width - 2 * padding);
    const yScale = (y: number) =>
      height - padding - ((y - yMin) / yRange) * (height - 2 * padding);

    return { xScale, yScale, xMin, xMax, yMin, yMax };
  }, [points, width, height]);

  const handlePointClick = (point: MetricSpacePoint) => {
    setSelectedPoint(point);
    onPointSelect?.(point);
  };

  // Calculate closest points to selected point
  const closestPoints = useMemo(() => {
    if (!selectedPoint) return [];

    const distances = points
      .filter((p) => p.id !== selectedPoint.id)
      .map((p) => ({
        point: p,
        distance: Math.sqrt(
          Math.pow(p.x - selectedPoint.x, 2) +
            Math.pow(p.y - selectedPoint.y, 2)
        ),
      }))
      .sort((a, b) => a.distance - b.distance)
      .slice(0, 5);

    return distances;
  }, [selectedPoint, points]);

  return (
    <div className="bg-card border border-border rounded-lg p-6">
      <div className="mb-4">
        <h3 className="text-lg font-semibold mb-2">
          Metric Space Visualization (PCA 2D Projection)
        </h3>
        <p className="text-sm text-muted-foreground">
          Each point represents a candidate profile. Click on a point to see the
          5 closest candidates.
        </p>
      </div>

      <div className="flex gap-6">
        <div className="flex-1">
          <svg
            width={width}
            height={height}
            className="border border-border rounded-lg bg-background"
          >
            {/* Grid lines */}
            <g opacity="0.1">
              {[0, 0.25, 0.5, 0.75, 1].map((t) => (
                <g key={`grid-${t}`}>
                  <line
                    x1={60}
                    y1={yScale(yMin + t * (yMax - yMin))}
                    x2={width - 60}
                    y2={yScale(yMin + t * (yMax - yMin))}
                    stroke="hsl(var(--foreground))"
                    strokeWidth="1"
                  />

                  <line
                    x1={xScale(xMin + t * (xMax - xMin))}
                    y1={60}
                    x2={xScale(xMin + t * (xMax - xMin))}
                    y2={height - 60}
                    stroke="hsl(var(--foreground))"
                    strokeWidth="1"
                  />
                </g>
              ))}
            </g>

            {/* Axes */}
            <line
              x1={60}
              y1={height - 60}
              x2={width - 60}
              y2={height - 60}
              stroke="hsl(var(--border))"
              strokeWidth="2"
            />

            <line
              x1={60}
              y1={60}
              x2={60}
              y2={height - 60}
              stroke="hsl(var(--border))"
              strokeWidth="2"
            />

            {/* Axis labels */}
            <text
              x={width / 2}
              y={height - 20}
              textAnchor="middle"
              className="text-sm fill-muted-foreground"
            >
              Principal Component 1
            </text>
            <text
              x={20}
              y={height / 2}
              textAnchor="middle"
              transform={`rotate(-90, 20, ${height / 2})`}
              className="text-sm fill-muted-foreground"
            >
              Principal Component 2
            </text>

            {/* Connection lines to closest points */}
            {selectedPoint &&
              closestPoints.map(({ point }) => (
                <line
                  key={`line-${point.id}`}
                  x1={xScale(selectedPoint.x)}
                  y1={yScale(selectedPoint.y)}
                  x2={xScale(point.x)}
                  y2={yScale(point.y)}
                  stroke="hsl(var(--primary))"
                  strokeWidth="1"
                  strokeDasharray="4 4"
                  opacity="0.3"
                />
              ))}

            {/* Points */}
            {points.map((point) => {
              const isSelected = selectedPoint?.id === point.id;
              const isClosest = closestPoints.some(
                (cp) => cp.point.id === point.id
              );
              const isHovered = hoveredPoint?.id === point.id;

              return (
                <circle
                  key={point.id}
                  cx={xScale(point.x)}
                  cy={yScale(point.y)}
                  r={isSelected ? 8 : isClosest ? 6 : 4}
                  fill={
                    isSelected
                      ? "hsl(var(--primary))"
                      : isClosest
                        ? "hsl(var(--chart-2))"
                        : "hsl(var(--muted-foreground))"
                  }
                  stroke={
                    isHovered
                      ? "hsl(var(--foreground))"
                      : "hsl(var(--background))"
                  }
                  strokeWidth={isHovered ? 2 : 1}
                  className="cursor-pointer transition-all"
                  onClick={() => handlePointClick(point)}
                  onMouseEnter={() => setHoveredPoint(point)}
                  onMouseLeave={() => setHoveredPoint(null)}
                />
              );
            })}
          </svg>

          <div className="mt-4 flex items-center gap-4 text-sm">
            <div className="flex items-center gap-2">
              <div className="w-3 h-3 rounded-full bg-primary"></div>
              <span className="text-muted-foreground">Selected</span>
            </div>
            <div className="flex items-center gap-2">
              <div
                className="w-3 h-3 rounded-full"
                style={{ backgroundColor: "hsl(var(--chart-2))" }}
              ></div>
              <span className="text-muted-foreground">Closest 5</span>
            </div>
            <div className="flex items-center gap-2">
              <div className="w-3 h-3 rounded-full bg-muted-foreground"></div>
              <span className="text-muted-foreground">Other points</span>
            </div>
          </div>
        </div>

        {/* Side panel */}
        <div className="w-80 space-y-4">
          {selectedPoint ? (
            <>
              <div className="p-4 bg-primary/5 border border-primary/20 rounded-lg">
                <h4 className="font-semibold mb-2">Selected Point</h4>
                <p className="text-sm text-muted-foreground mb-3">
                  {selectedPoint.label}
                </p>
                <div className="space-y-1 text-xs">
                  {Object.entries(selectedPoint.attributes).map(
                    ([key, value]) => (
                      <div key={key} className="flex justify-between">
                        <span className="text-muted-foreground">{key}:</span>
                        <span className="font-medium">{value}</span>
                      </div>
                    )
                  )}
                </div>
              </div>

              <div className="space-y-2">
                <h4 className="font-semibold text-sm">5 Closest Points</h4>
                {closestPoints.map(({ point, distance }, index) => (
                  <div
                    key={point.id}
                    className="p-3 bg-muted/50 rounded-lg cursor-pointer hover:bg-muted transition-colors"
                    onClick={() => handlePointClick(point)}
                  >
                    <div className="flex items-center justify-between mb-1">
                      <span className="text-sm font-medium">
                        #{index + 1} {point.label}
                      </span>
                      <span className="text-xs text-muted-foreground">
                        d={distance.toFixed(3)}
                      </span>
                    </div>
                    <div className="text-xs text-muted-foreground">
                      {Object.entries(point.attributes)
                        .slice(0, 2)
                        .map(([key, value]) => (
                          <span key={key} className="mr-2">
                            {key}: {value}
                          </span>
                        ))}
                    </div>
                  </div>
                ))}
              </div>
            </>
          ) : (
            <div className="p-4 bg-muted/50 rounded-lg text-center text-sm text-muted-foreground">
              Click on a point to see details and closest neighbors
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
