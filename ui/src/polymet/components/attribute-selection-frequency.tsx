import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import {
  BarChart,
  Bar,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
  Cell,
} from "recharts";
import { ChartContainer, ChartTooltip } from "@/components/ui/chart";

interface AttributeFrequency {
  attribute: string;
  count: number;
  percentage: number;
}

interface AttributeSelectionFrequencyProps {
  data: AttributeFrequency[];
  totalRespondents: number;
  title?: string;
}

export function AttributeSelectionFrequency({
  data,
  totalRespondents,
  title = "Most Important Attributes Selected",
}: AttributeSelectionFrequencyProps) {
  // Sort by percentage descending
  const sortedData = [...data].sort((a, b) => b.percentage - a.percentage);

  // Color scale based on percentage
  const getColor = (percentage: number) => {
    if (percentage >= 60) return "hsl(var(--chart-1))";
    if (percentage >= 40) return "hsl(var(--chart-2))";
    if (percentage >= 20) return "hsl(var(--primary))";
    return "hsl(var(--muted-foreground))";
  };

  return (
    <Card>
      <CardHeader>
        <CardTitle>{title}</CardTitle>
        <CardDescription>
          Percentage of participants who selected each attribute as one of their
          top 5 most important (n={totalRespondents})
        </CardDescription>
      </CardHeader>
      <CardContent>
        <div className="space-y-6">
          {/* Bar chart */}
          <ChartContainer className="h-[500px]" config={{}}>
            <ResponsiveContainer width="100%" height="100%">
              <BarChart
                data={sortedData}
                layout="vertical"
                margin={{ left: 150, right: 40, top: 20, bottom: 20 }}
              >
                <CartesianGrid
                  strokeDasharray="3 3"
                  stroke="hsl(var(--border))"
                />

                <XAxis
                  type="number"
                  domain={[0, 100]}
                  stroke="hsl(var(--muted-foreground))"
                  label={{
                    value: "Percentage (%)",
                    position: "insideBottom",
                    offset: -10,
                  }}
                />

                <YAxis
                  type="category"
                  dataKey="attribute"
                  stroke="hsl(var(--muted-foreground))"
                  width={140}
                />

                <ChartTooltip
                  content={({ active, payload }) => {
                    if (active && payload && payload.length) {
                      const data = payload[0].payload;
                      return (
                        <div className="bg-popover text-popover-foreground p-3 rounded-lg shadow-lg border border-border">
                          <p className="font-semibold">{data.attribute}</p>
                          <p className="text-sm">
                            Selected by: {data.count} participants
                          </p>
                          <p className="text-sm">
                            Percentage: {data.percentage.toFixed(1)}%
                          </p>
                        </div>
                      );
                    }
                    return null;
                  }}
                />

                <Bar dataKey="percentage" radius={[0, 4, 4, 0]}>
                  {sortedData.map((entry, index) => (
                    <Cell
                      key={`cell-${index}`}
                      fill={getColor(entry.percentage)}
                    />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </ChartContainer>

          {/* Top 5 summary */}
          <div className="bg-muted/50 rounded-lg p-4 space-y-3">
            <h4 className="text-sm font-semibold">
              Top 5 Most Selected Attributes
            </h4>
            <div className="grid grid-cols-1 md:grid-cols-5 gap-3">
              {sortedData.slice(0, 5).map((item, i) => (
                <div
                  key={i}
                  className="bg-background rounded-lg p-3 border border-border"
                >
                  <div className="text-2xl font-bold text-primary">
                    #{i + 1}
                  </div>
                  <div className="text-sm font-medium mt-1">
                    {item.attribute}
                  </div>
                  <div className="text-xs text-muted-foreground mt-1">
                    {item.percentage.toFixed(1)}%
                  </div>
                </div>
              ))}
            </div>
          </div>

          {/* Statistics */}
          <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
            <div className="bg-muted/30 rounded-lg p-4">
              <div className="text-xs text-muted-foreground">Most Selected</div>
              <div className="text-lg font-bold mt-1">
                {sortedData[0]?.attribute}
              </div>
              <div className="text-sm text-primary">
                {sortedData[0]?.percentage.toFixed(1)}%
              </div>
            </div>
            <div className="bg-muted/30 rounded-lg p-4">
              <div className="text-xs text-muted-foreground">
                Least Selected
              </div>
              <div className="text-lg font-bold mt-1">
                {sortedData[sortedData.length - 1]?.attribute}
              </div>
              <div className="text-sm text-muted-foreground">
                {sortedData[sortedData.length - 1]?.percentage.toFixed(1)}%
              </div>
            </div>
            <div className="bg-muted/30 rounded-lg p-4">
              <div className="text-xs text-muted-foreground">
                Average Selection
              </div>
              <div className="text-lg font-bold mt-1">
                {(
                  sortedData.reduce((sum, d) => sum + d.percentage, 0) /
                  sortedData.length
                ).toFixed(1)}
                %
              </div>
            </div>
            <div className="bg-muted/30 rounded-lg p-4">
              <div className="text-xs text-muted-foreground">
                Total Attributes
              </div>
              <div className="text-lg font-bold mt-1">{sortedData.length}</div>
            </div>
          </div>
        </div>
      </CardContent>
    </Card>
  );
}
