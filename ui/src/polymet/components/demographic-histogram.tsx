import { useMemo } from "react";

interface HistogramDataPoint {
  label: string;
  count: number;
  percentage: number;
}

interface DemographicHistogramProps {
  data: HistogramDataPoint[];
  title: string;
  color?: string;
}

export function DemographicHistogram({
  data,
  title,
  color = "hsl(var(--primary))",
}: DemographicHistogramProps) {
  const maxCount = useMemo(() => Math.max(...data.map((d) => d.count)), [data]);

  const chartHeight = 300;
  const barSpacing = 8;
  const totalBars = data.length;
  const availableWidth = 600;
  const barWidth = Math.max(
    (availableWidth - (totalBars - 1) * barSpacing) / totalBars,
    40
  );

  return (
    <div className="bg-card border border-border rounded-lg p-6">
      <h3 className="text-lg font-semibold mb-6">{title}</h3>

      <div className="space-y-4">
        {data.map((item, index) => {
          const barHeight = maxCount > 0 ? (item.count / maxCount) * 200 : 0;

          return (
            <div key={item.label} className="space-y-2">
              <div className="flex items-center justify-between text-sm">
                <span className="font-medium">{item.label}</span>
                <span className="text-muted-foreground">
                  {item.count} ({item.percentage.toFixed(1)}%)
                </span>
              </div>

              <div className="relative h-8 bg-muted rounded-md overflow-hidden">
                <div
                  className="absolute left-0 top-0 h-full bg-primary transition-all duration-300"
                  style={{ width: `${item.percentage}%` }}
                />
              </div>
            </div>
          );
        })}
      </div>

      <div className="mt-6 pt-4 border-t border-border">
        <div className="text-sm text-muted-foreground">
          Total responses:{" "}
          <span className="font-semibold text-foreground">
            {data.reduce((sum, item) => sum + item.count, 0)}
          </span>
        </div>
      </div>
    </div>
  );
}
