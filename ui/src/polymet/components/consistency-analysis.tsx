import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import {
  ScatterChart,
  Scatter,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
  Cell,
} from "recharts";
import { ChartContainer, ChartTooltip } from "@/components/ui/chart";

interface ConsistencyDataPoint {
  participantId: string;
  binaryChoiceScore: number;
  ratingScore: number;
  rankingScore: number;
  overallConsistency: number;
}

interface ConsistencyAnalysisProps {
  data: ConsistencyDataPoint[];
  title?: string;
}

export function ConsistencyAnalysis({
  data,
  title = "Response Consistency Analysis",
}: ConsistencyAnalysisProps) {
  // Calculate statistics
  const avgConsistency =
    data.reduce((sum, d) => sum + d.overallConsistency, 0) / data.length;
  const highConsistency = data.filter(
    (d) => d.overallConsistency >= 0.7
  ).length;
  const mediumConsistency = data.filter(
    (d) => d.overallConsistency >= 0.4 && d.overallConsistency < 0.7
  ).length;
  const lowConsistency = data.filter((d) => d.overallConsistency < 0.4).length;

  // Prepare scatter data for binary vs rating
  const binaryVsRating = data.map((d) => ({
    x: d.binaryChoiceScore,
    y: d.ratingScore,
    consistency: d.overallConsistency,
  }));

  // Prepare scatter data for rating vs ranking
  const ratingVsRanking = data.map((d) => ({
    x: d.ratingScore,
    y: d.rankingScore,
    consistency: d.overallConsistency,
  }));

  // Consistency distribution
  const consistencyBins = [
    {
      range: "0-20%",
      count: data.filter((d) => d.overallConsistency < 0.2).length,
    },
    {
      range: "20-40%",
      count: data.filter(
        (d) => d.overallConsistency >= 0.2 && d.overallConsistency < 0.4
      ).length,
    },
    {
      range: "40-60%",
      count: data.filter(
        (d) => d.overallConsistency >= 0.4 && d.overallConsistency < 0.6
      ).length,
    },
    {
      range: "60-80%",
      count: data.filter(
        (d) => d.overallConsistency >= 0.6 && d.overallConsistency < 0.8
      ).length,
    },
    {
      range: "80-100%",
      count: data.filter((d) => d.overallConsistency >= 0.8).length,
    },
  ];

  const getConsistencyColor = (consistency: number) => {
    if (consistency >= 0.7) return "hsl(var(--chart-1))";
    if (consistency >= 0.4) return "hsl(var(--primary))";
    return "hsl(var(--chart-5))";
  };

  return (
    <Card>
      <CardHeader>
        <CardTitle>{title}</CardTitle>
        <CardDescription>
          Analyzing how consistently participants respond across different
          question types
        </CardDescription>
      </CardHeader>
      <CardContent>
        <div className="space-y-8">
          {/* Summary statistics */}
          <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
            <div className="bg-muted/30 rounded-lg p-4">
              <div className="text-xs text-muted-foreground">
                Average Consistency
              </div>
              <div className="text-2xl font-bold mt-1">
                {(avgConsistency * 100).toFixed(1)}%
              </div>
            </div>
            <div className="bg-chart-1/10 rounded-lg p-4 border border-chart-1/20">
              <div className="text-xs text-muted-foreground">High (≥70%)</div>
              <div className="text-2xl font-bold mt-1 text-chart-1">
                {highConsistency}
              </div>
              <div className="text-xs text-muted-foreground">
                {((highConsistency / data.length) * 100).toFixed(1)}%
              </div>
            </div>
            <div className="bg-primary/10 rounded-lg p-4 border border-primary/20">
              <div className="text-xs text-muted-foreground">
                Medium (40-70%)
              </div>
              <div className="text-2xl font-bold mt-1 text-primary">
                {mediumConsistency}
              </div>
              <div className="text-xs text-muted-foreground">
                {((mediumConsistency / data.length) * 100).toFixed(1)}%
              </div>
            </div>
            <div className="bg-chart-5/10 rounded-lg p-4 border border-chart-5/20">
              <div className="text-xs text-muted-foreground">Low (&lt;40%)</div>
              <div className="text-2xl font-bold mt-1 text-chart-5">
                {lowConsistency}
              </div>
              <div className="text-xs text-muted-foreground">
                {((lowConsistency / data.length) * 100).toFixed(1)}%
              </div>
            </div>
          </div>

          {/* Consistency distribution */}
          <div>
            <h4 className="text-sm font-semibold mb-4">
              Consistency Distribution
            </h4>
            <div className="space-y-3">
              {consistencyBins.map((bin, i) => {
                const percentage = (bin.count / data.length) * 100;
                return (
                  <div key={i} className="space-y-1">
                    <div className="flex items-center justify-between text-sm">
                      <span className="font-medium">{bin.range}</span>
                      <span className="text-muted-foreground">
                        {bin.count} participants ({percentage.toFixed(1)}%)
                      </span>
                    </div>
                    <div className="w-full bg-muted rounded-full h-2">
                      <div
                        className="bg-primary rounded-full h-2 transition-all"
                        style={{ width: `${percentage}%` }}
                      />
                    </div>
                  </div>
                );
              })}
            </div>
          </div>

          {/* Scatter plots */}
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            {/* Binary Choice vs Rating */}
            <div>
              <h4 className="text-sm font-semibold mb-3">
                Binary Choice vs Rating Scores
              </h4>
              <ChartContainer className="h-[300px]" config={{}}>
                <ResponsiveContainer width="100%" height="100%">
                  <ScatterChart
                    margin={{ top: 20, right: 20, bottom: 20, left: 20 }}
                  >
                    <CartesianGrid
                      strokeDasharray="3 3"
                      stroke="hsl(var(--border))"
                    />

                    <XAxis
                      type="number"
                      dataKey="x"
                      domain={[0, 1]}
                      stroke="hsl(var(--muted-foreground))"
                      label={{
                        value: "Binary Choice Score",
                        position: "insideBottom",
                        offset: -10,
                      }}
                    />

                    <YAxis
                      type="number"
                      dataKey="y"
                      domain={[0, 1]}
                      stroke="hsl(var(--muted-foreground))"
                      label={{
                        value: "Rating Score",
                        angle: -90,
                        position: "insideLeft",
                      }}
                    />

                    <ChartTooltip
                      content={({ active, payload }) => {
                        if (active && payload && payload.length) {
                          const data = payload[0].payload;
                          return (
                            <div className="bg-popover text-popover-foreground p-3 rounded-lg shadow-lg border border-border">
                              <p className="text-sm">
                                Binary: {(data.x * 100).toFixed(1)}%
                              </p>
                              <p className="text-sm">
                                Rating: {(data.y * 100).toFixed(1)}%
                              </p>
                              <p className="text-sm font-semibold">
                                Consistency:{" "}
                                {(data.consistency * 100).toFixed(1)}%
                              </p>
                            </div>
                          );
                        }
                        return null;
                      }}
                    />

                    <Scatter data={binaryVsRating}>
                      {binaryVsRating.map((entry, index) => (
                        <Cell
                          key={`cell-${index}`}
                          fill={getConsistencyColor(entry.consistency)}
                          opacity={0.6}
                        />
                      ))}
                    </Scatter>
                  </ScatterChart>
                </ResponsiveContainer>
              </ChartContainer>
            </div>

            {/* Rating vs Ranking */}
            <div>
              <h4 className="text-sm font-semibold mb-3">
                Rating vs Ranking Scores
              </h4>
              <ChartContainer className="h-[300px]" config={{}}>
                <ResponsiveContainer width="100%" height="100%">
                  <ScatterChart
                    margin={{ top: 20, right: 20, bottom: 20, left: 20 }}
                  >
                    <CartesianGrid
                      strokeDasharray="3 3"
                      stroke="hsl(var(--border))"
                    />

                    <XAxis
                      type="number"
                      dataKey="x"
                      domain={[0, 1]}
                      stroke="hsl(var(--muted-foreground))"
                      label={{
                        value: "Rating Score",
                        position: "insideBottom",
                        offset: -10,
                      }}
                    />

                    <YAxis
                      type="number"
                      dataKey="y"
                      domain={[0, 1]}
                      stroke="hsl(var(--muted-foreground))"
                      label={{
                        value: "Ranking Score",
                        angle: -90,
                        position: "insideLeft",
                      }}
                    />

                    <ChartTooltip
                      content={({ active, payload }) => {
                        if (active && payload && payload.length) {
                          const data = payload[0].payload;
                          return (
                            <div className="bg-popover text-popover-foreground p-3 rounded-lg shadow-lg border border-border">
                              <p className="text-sm">
                                Rating: {(data.x * 100).toFixed(1)}%
                              </p>
                              <p className="text-sm">
                                Ranking: {(data.y * 100).toFixed(1)}%
                              </p>
                              <p className="text-sm font-semibold">
                                Consistency:{" "}
                                {(data.consistency * 100).toFixed(1)}%
                              </p>
                            </div>
                          );
                        }
                        return null;
                      }}
                    />

                    <Scatter data={ratingVsRanking}>
                      {ratingVsRanking.map((entry, index) => (
                        <Cell
                          key={`cell-${index}`}
                          fill={getConsistencyColor(entry.consistency)}
                          opacity={0.6}
                        />
                      ))}
                    </Scatter>
                  </ScatterChart>
                </ResponsiveContainer>
              </ChartContainer>
            </div>
          </div>

          {/* Insights */}
          <div className="bg-muted/50 rounded-lg p-4 space-y-2">
            <h4 className="text-sm font-semibold">Interpretation</h4>
            <ul className="text-sm text-muted-foreground space-y-1">
              <li className="flex items-start gap-2">
                <span className="text-primary mt-0.5">•</span>
                <span>
                  <strong>High consistency</strong> indicates participants have
                  stable preferences across different question formats
                </span>
              </li>
              <li className="flex items-start gap-2">
                <span className="text-primary mt-0.5">•</span>
                <span>
                  <strong>Low consistency</strong> may suggest question format
                  significantly affects responses or participants are uncertain
                </span>
              </li>
              <li className="flex items-start gap-2">
                <span className="text-primary mt-0.5">•</span>
                <span>
                  Points closer to the diagonal line in scatter plots indicate
                  higher agreement between question types
                </span>
              </li>
            </ul>
          </div>
        </div>
      </CardContent>
    </Card>
  );
}
