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
  Cell,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  Legend,
  ResponsiveContainer,
} from "recharts";
import { ChartContainer, ChartTooltip } from "@/components/ui/chart";

interface ScenarioData {
  attribute: string;
  scenario1: number;
  scenario2: number;
  difference: number;
}

interface ScenarioComparisonChartProps {
  data: ScenarioData[];
  scenario1Name: string;
  scenario2Name: string;
  title?: string;
}

export function ScenarioComparisonChart({
  data,
  scenario1Name,
  scenario2Name,
  title = "Scenario Comparison Analysis",
}: ScenarioComparisonChartProps) {
  return (
    <Card>
      <CardHeader>
        <CardTitle>{title}</CardTitle>
        <CardDescription>
          Comparing attribute importance between {scenario1Name} and{" "}
          {scenario2Name}
        </CardDescription>
      </CardHeader>
      <CardContent>
        <div className="space-y-8">
          {/* Side-by-side comparison */}
          <div>
            <h4 className="text-sm font-semibold mb-4">
              Attribute Importance by Scenario
            </h4>
            <ChartContainer className="h-[400px]" config={{}}>
              <ResponsiveContainer width="100%" height="100%">
                <BarChart
                  data={data}
                  layout="vertical"
                  margin={{ left: 120, right: 20, top: 20, bottom: 20 }}
                >
                  <CartesianGrid
                    strokeDasharray="3 3"
                    stroke="hsl(var(--border))"
                  />

                  <XAxis
                    type="number"
                    domain={[-0.5, 0.5]}
                    stroke="hsl(var(--muted-foreground))"
                  />

                  <YAxis
                    type="category"
                    dataKey="attribute"
                    stroke="hsl(var(--muted-foreground))"
                    width={110}
                  />

                  <ChartTooltip />

                  <Legend />

                  <Bar
                    dataKey="scenario1"
                    fill="hsl(var(--chart-1))"
                    name={scenario1Name}
                    radius={[0, 4, 4, 0]}
                  />

                  <Bar
                    dataKey="scenario2"
                    fill="hsl(var(--chart-2))"
                    name={scenario2Name}
                    radius={[0, 4, 4, 0]}
                  />
                </BarChart>
              </ResponsiveContainer>
            </ChartContainer>
          </div>

          {/* Difference chart */}
          <div>
            <h4 className="text-sm font-semibold mb-4">
              Difference in Importance (Scenario 2 - Scenario 1)
            </h4>
            <ChartContainer className="h-[300px]" config={{}}>
              <ResponsiveContainer width="100%" height="100%">
                <BarChart
                  data={data}
                  layout="vertical"
                  margin={{ left: 120, right: 20, top: 20, bottom: 20 }}
                >
                  <CartesianGrid
                    strokeDasharray="3 3"
                    stroke="hsl(var(--border))"
                  />

                  <XAxis
                    type="number"
                    domain={[-0.3, 0.3]}
                    stroke="hsl(var(--muted-foreground))"
                  />

                  <YAxis
                    type="category"
                    dataKey="attribute"
                    stroke="hsl(var(--muted-foreground))"
                    width={110}
                  />

                  <ChartTooltip />

                  <Bar
                    dataKey="difference"
                    name="Difference"
                    radius={4}
                  >
                    {data.map((entry, index) => (
                      <Cell
                        key={`cell-${index}`}
                        fill={
                          entry.difference > 0
                            ? "hsl(var(--chart-1))"
                            : "hsl(var(--chart-5))"
                        }
                      />
                    ))}
                  </Bar>
                </BarChart>
              </ResponsiveContainer>
            </ChartContainer>
          </div>

          {/* Key insights */}
          <div className="bg-muted/50 rounded-lg p-4 space-y-2">
            <h4 className="text-sm font-semibold">Key Insights</h4>
            <ul className="text-sm text-muted-foreground space-y-1">
              {data
                .sort((a, b) => Math.abs(b.difference) - Math.abs(a.difference))
                .slice(0, 3)
                .map((item, i) => (
                  <li key={i} className="flex items-start gap-2">
                    <span className="text-primary mt-0.5">•</span>
                    <span>
                      <strong>{item.attribute}</strong> is{" "}
                      {Math.abs(item.difference * 100).toFixed(1)}%
                      {item.difference > 0 ? " more" : " less"} important in{" "}
                      {item.difference > 0 ? scenario2Name : scenario1Name}
                    </span>
                  </li>
                ))}
            </ul>
          </div>
        </div>
      </CardContent>
    </Card>
  );
}
