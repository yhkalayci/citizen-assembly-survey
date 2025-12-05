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
  PieChart,
  Pie,
  Legend,
} from "recharts";
import { ChartContainer, ChartTooltip } from "@/components/ui/chart";

interface HomophilyScore {
  attribute: string;
  homophilyScore: number; // -1 (diversity preference) to +1 (similarity preference)
  sampleSize: number;
}

interface HomophilyDiversityChartProps {
  data: HomophilyScore[];
  title?: string;
}

export function HomophilyDiversityChart({
  data,
  title = "Homophily vs Diversity Preference",
}: HomophilyDiversityChartProps) {
  // Calculate overall preference
  const avgHomophily =
    data.reduce((sum, d) => sum + d.homophilyScore, 0) / data.length;

  // Count preferences
  const similarityPreference = data.filter(
    (d) => d.homophilyScore > 0.2
  ).length;
  const diversityPreference = data.filter(
    (d) => d.homophilyScore < -0.2
  ).length;
  const neutral = data.filter((d) => Math.abs(d.homophilyScore) <= 0.2).length;

  // Pie chart data
  const pieData = [
    {
      name: "Similarity Preference",
      value: similarityPreference,
      fill: "hsl(var(--chart-1))",
    },
    { name: "Neutral", value: neutral, fill: "hsl(var(--muted-foreground))" },
    {
      name: "Diversity Preference",
      value: diversityPreference,
      fill: "hsl(var(--chart-2))",
    },
  ];

  const getBarColor = (score: number) => {
    if (score > 0.2) return "hsl(var(--chart-1))"; // Similarity
    if (score < -0.2) return "hsl(var(--chart-2))"; // Diversity
    return "hsl(var(--muted-foreground))"; // Neutral
  };

  return (
    <Card>
      <CardHeader>
        <CardTitle>{title}</CardTitle>
        <CardDescription>
          Do participants prefer representatives similar to themselves
          (homophily) or diverse from themselves?
        </CardDescription>
      </CardHeader>
      <CardContent>
        <div className="space-y-8">
          {/* Overall summary */}
          <div className="grid grid-cols-1 md:grid-cols-4 gap-4">
            <div className="bg-muted/30 rounded-lg p-4">
              <div className="text-xs text-muted-foreground">
                Overall Tendency
              </div>
              <div className="text-2xl font-bold mt-1">
                {avgHomophily > 0.1
                  ? "Similarity"
                  : avgHomophily < -0.1
                    ? "Diversity"
                    : "Neutral"}
              </div>
              <div className="text-sm text-muted-foreground">
                Score: {avgHomophily.toFixed(2)}
              </div>
            </div>
            <div className="bg-chart-1/10 rounded-lg p-4 border border-chart-1/20">
              <div className="text-xs text-muted-foreground">
                Similarity Preference
              </div>
              <div className="text-2xl font-bold mt-1 text-chart-1">
                {similarityPreference}
              </div>
              <div className="text-xs text-muted-foreground">
                {((similarityPreference / data.length) * 100).toFixed(1)}% of
                attributes
              </div>
            </div>
            <div className="bg-muted/30 rounded-lg p-4">
              <div className="text-xs text-muted-foreground">Neutral</div>
              <div className="text-2xl font-bold mt-1">{neutral}</div>
              <div className="text-xs text-muted-foreground">
                {((neutral / data.length) * 100).toFixed(1)}% of attributes
              </div>
            </div>
            <div className="bg-chart-2/10 rounded-lg p-4 border border-chart-2/20">
              <div className="text-xs text-muted-foreground">
                Diversity Preference
              </div>
              <div className="text-2xl font-bold mt-1 text-chart-2">
                {diversityPreference}
              </div>
              <div className="text-xs text-muted-foreground">
                {((diversityPreference / data.length) * 100).toFixed(1)}% of
                attributes
              </div>
            </div>
          </div>

          {/* Bar chart by attribute */}
          <div>
            <h4 className="text-sm font-semibold mb-4">
              Homophily Score by Attribute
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
                    domain={[-1, 1]}
                    stroke="hsl(var(--muted-foreground))"
                    label={{
                      value: "← Diversity Preference | Similarity Preference →",
                      position: "insideBottom",
                      offset: -10,
                    }}
                  />

                  <YAxis
                    type="category"
                    dataKey="attribute"
                    stroke="hsl(var(--muted-foreground))"
                    width={110}
                  />

                  <ChartTooltip
                    content={({ active, payload }) => {
                      if (active && payload && payload.length) {
                        const data = payload[0].payload;
                        const preference =
                          data.homophilyScore > 0.2
                            ? "Similarity"
                            : data.homophilyScore < -0.2
                              ? "Diversity"
                              : "Neutral";
                        return (
                          <div className="bg-popover text-popover-foreground p-3 rounded-lg shadow-lg border border-border">
                            <p className="font-semibold">{data.attribute}</p>
                            <p className="text-sm">
                              Score: {data.homophilyScore.toFixed(3)}
                            </p>
                            <p className="text-sm">Preference: {preference}</p>
                            <p className="text-xs text-muted-foreground">
                              n={data.sampleSize}
                            </p>
                          </div>
                        );
                      }
                      return null;
                    }}
                  />

                  <Bar dataKey="homophilyScore" radius={4}>
                    {data.map((entry, index) => (
                      <Cell
                        key={`cell-${index}`}
                        fill={getBarColor(entry.homophilyScore)}
                      />
                    ))}
                  </Bar>
                </BarChart>
              </ResponsiveContainer>
            </ChartContainer>
          </div>

          {/* Pie chart distribution */}
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            <div>
              <h4 className="text-sm font-semibold mb-4">
                Overall Distribution
              </h4>
              <ChartContainer className="h-[300px]" config={{}}>
                <ResponsiveContainer width="100%" height="100%">
                  <PieChart>
                    <Pie
                      data={pieData}
                      cx="50%"
                      cy="50%"
                      labelLine={false}
                      label={({ name, percent }) =>
                        `${name}: ${(percent * 100).toFixed(0)}%`
                      }
                      outerRadius={100}
                      dataKey="value"
                    >
                      {pieData.map((entry, index) => (
                        <Cell key={`cell-${index}`} fill={entry.fill} />
                      ))}
                    </Pie>
                    <ChartTooltip />
                  </PieChart>
                </ResponsiveContainer>
              </ChartContainer>
            </div>

            <div className="flex flex-col justify-center space-y-4">
              <div className="bg-muted/50 rounded-lg p-4 space-y-2">
                <h4 className="text-sm font-semibold">Key Findings</h4>
                <ul className="text-sm text-muted-foreground space-y-2">
                  <li className="flex items-start gap-2">
                    <span className="text-chart-1 mt-0.5">•</span>
                    <span>
                      <strong>Similarity Preference (Homophily):</strong>{" "}
                      Participants prefer representatives who share their
                      demographic characteristics
                    </span>
                  </li>
                  <li className="flex items-start gap-2">
                    <span className="text-chart-2 mt-0.5">•</span>
                    <span>
                      <strong>Diversity Preference:</strong> Participants prefer
                      representatives who are different from themselves
                    </span>
                  </li>
                  <li className="flex items-start gap-2">
                    <span className="text-muted-foreground mt-0.5">•</span>
                    <span>
                      <strong>Neutral:</strong> The attribute doesn't show a
                      clear preference for similarity or diversity
                    </span>
                  </li>
                </ul>
              </div>

              {/* Top attributes */}
              <div className="space-y-2">
                <div className="text-xs font-semibold text-muted-foreground">
                  STRONGEST SIMILARITY PREFERENCE
                </div>
                <div className="bg-chart-1/10 rounded-lg p-3 border border-chart-1/20">
                  <div className="font-semibold text-chart-1">
                    {
                      [...data].sort(
                        (a, b) => b.homophilyScore - a.homophilyScore
                      )[0]?.attribute
                    }
                  </div>
                  <div className="text-sm text-muted-foreground">
                    Score:{" "}
                    {[...data]
                      .sort((a, b) => b.homophilyScore - a.homophilyScore)[0]
                      ?.homophilyScore.toFixed(3)}
                  </div>
                </div>
              </div>

              <div className="space-y-2">
                <div className="text-xs font-semibold text-muted-foreground">
                  STRONGEST DIVERSITY PREFERENCE
                </div>
                <div className="bg-chart-2/10 rounded-lg p-3 border border-chart-2/20">
                  <div className="font-semibold text-chart-2">
                    {
                      [...data].sort(
                        (a, b) => a.homophilyScore - b.homophilyScore
                      )[0]?.attribute
                    }
                  </div>
                  <div className="text-sm text-muted-foreground">
                    Score:{" "}
                    {[...data]
                      .sort((a, b) => a.homophilyScore - b.homophilyScore)[0]
                      ?.homophilyScore.toFixed(3)}
                  </div>
                </div>
              </div>
            </div>
          </div>

          {/* Methodology note */}
          <div className="bg-muted/30 rounded-lg p-4 text-xs text-muted-foreground">
            <strong>Methodology:</strong> Homophily scores are calculated by
            comparing participants' ratings/rankings of candidates who share
            their attributes vs. those who don't. Positive scores indicate
            preference for similarity, negative scores indicate preference for
            diversity.
          </div>
        </div>
      </CardContent>
    </Card>
  );
}
