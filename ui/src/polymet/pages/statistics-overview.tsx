import { useState, useEffect } from "react";
import { Link } from "react-router-dom";
import { Button } from "@/components/ui/button";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { AMCEChart } from "@/polymet/components/amce-chart";
import { DemographicCarousel } from "@/polymet/components/demographic-carousel";
import { MetricSpaceViz } from "@/polymet/components/metric-space-viz";
import { AttributeSelectionFrequency } from "@/polymet/components/attribute-selection-frequency";
import {
  UsersIcon,
  ClipboardListIcon,
  ClockIcon,
  BarChart3Icon,
  ArrowLeftIcon,
  Loader2,
} from "lucide-react";
import { getStats } from "@/lib/api";

// Interfaces based on new Backend Structure
interface OverallStats {
  totalResponses: number;
  binaryChoices: number;
  ratings: number;
  rankings: number;
  avgCompletionTime: number;
}

interface DemographicStat {
  value: string;
  totalResponses: number;
}

interface DemographicGroup {
  title: string;
  stats: DemographicStat[];
}

interface AMCEStats {
  value: string;
  average: number;
  confidenceInterval: [number, number];
}

interface AMCEGroup {
  title: string;
  stats: AMCEStats[];
}

interface MetricSpacePoint {
  x: number;
  y: number;
  "candidate configuration": Record<string, string>;
  label?: string; // Optional label if we want to show candidate ID
}

interface MetricSpaceData {
  train_results: {
    "train accuracy": number;
    "test accuracy": number;
  };
  points: MetricSpacePoint[];
  distance_matrix: number[][];
}

interface AttributeSelectionStat {
  label: string;
  count: number;
  percentage: number;
}

interface TopicStats {
  topic: string;
  overallStats: OverallStats;
  demographics: DemographicGroup[];
  amce: AMCEGroup[];
  amce_filtered: { filter: string; stats: AMCEGroup[] }[];
  metric_space: MetricSpaceData;
  attributeSelection: AttributeSelectionStat[];
}

export function StatisticsOverview() {
  const [stats, setStats] = useState<TopicStats[] | null>(null);
  const [selectedTopic, setSelectedTopic] = useState<string>("");
  const [demographicFilter, setDemographicFilter] = useState<string>("all"); // Currently unused but kept for potential future use with amce_filtered
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const fetchStats = async () => {
      try {
        const data = await getStats();
        // The API returns { id: ..., data: [...] } or just [...] depending on implementation.
        // Assuming getStats returns the 'data' field of Statistics model which is List<TopicStats>
        // If getStats returns the Statistics object { id: 1, data: [...] }, we need to access .data
        // But getStats in frontend usually unwraps response.
        // Let's assume data is the array. If it's an object with data property, we'll fix it.
        // Safely checking:
        const topicsData = Array.isArray(data) ? data : (data.data || []);
        
        if (topicsData.length > 0) {
            setStats(topicsData);
            setSelectedTopic(topicsData[0].topic);
        } else {
            setStats([]);
        }
      } catch (err) {
        setError("Failed to load statistics");
        console.error(err);
      } finally {
        setLoading(false);
      }
    };

    fetchStats();
  }, []);

  if (loading) {
    return (
      <div className="min-h-screen bg-background flex items-center justify-center">
        <Loader2 className="h-8 w-8 animate-spin" />
      </div>
    );
  }

  if (error || !stats || stats.length === 0) {
    return (
      <div className="min-h-screen bg-background flex flex-col items-center justify-center gap-4">
        <p className="text-destructive">{error || "No data available"}</p>
        <Link to="/">
          <Button variant="ghost" className="gap-2">
            <ArrowLeftIcon className="w-4 h-4" />
            Back to Landing Page
          </Button>
        </Link>
        <Button onClick={() => window.location.reload()}>Retry</Button>
      </div>
    );
  }

  const currentTopicStats = stats.find(s => s.topic === selectedTopic) || stats[0];
  const {
    overallStats,
    demographics,
    amce,
    amce_filtered = [],
    metric_space,
    attributeSelection,
  } = currentTopicStats;

  // Transform demographics for Carousel
  const demographicCategories = demographics.map(group => {
      // Calculate total for percentage
      const groupTotal = group.stats.reduce((acc, curr) => acc + curr.totalResponses, 0);
      return {
          title: group.title,
          data: group.stats.map(s => ({
              label: s.value,
              count: s.totalResponses,
              percentage: groupTotal > 0 ? (s.totalResponses / groupTotal) * 100 : 0
          }))
      };
  });

  // Determine which AMCE data to use based on filter
  const targetAMCEGroup = demographicFilter === "all" 
      ? amce 
      : (amce_filtered.find(f => f.filter === demographicFilter)?.stats || []);

  // Transform AMCE for Chart
  // AMCEChart expects { attribute: string, value: number, confidenceInterval: ... }
  // We flatten the groups. Attribute name will be "Group: Value"
  const amceData = targetAMCEGroup.flatMap(group => 
      group.stats.map(stat => ({
          attribute: `${group.title}: ${stat.value}`,
          value: stat.average,
          confidenceInterval: stat.confidenceInterval
      }))
  );

  // Transform Metric Space Points
  const metricPoints = metric_space.points.map((p, idx) => ({
      id: `p-${idx}`,
      x: p.x,
      y: p.y,
      label: p.label || `Candidate ${idx + 1}`,
      attributes: p["candidate configuration"]
  }));

  // Transform Attribute Selection
  const attrSelectionData = attributeSelection.map(s => ({
      attribute: s.label,
      count: s.count,
      percentage: s.percentage
  }));

  return (
    <div className="min-h-screen bg-background">
      <div className="container mx-auto px-4 py-12 max-w-7xl">
        {/* Header */}
        <div className="mb-8">
          <Link to="/" className="inline-block mb-4">
            <Button variant="ghost" className="gap-2">
              <ArrowLeftIcon className="w-4 h-4" />
              Back to Landing Page
            </Button>
          </Link>
          <h1 className="text-4xl font-bold mb-2">Survey Statistics</h1>
          <p className="text-muted-foreground">
            Comprehensive analysis of citizen assembly representation survey responses
          </p>
        </div>

        {/* Topic Tabs */}
        <Tabs
          value={selectedTopic}
          onValueChange={setSelectedTopic}
          className="space-y-8"
        >
          <TabsList className="grid w-full max-w-md grid-cols-2">
             {stats.map(topicStat => (
                 <TabsTrigger key={topicStat.topic} value={topicStat.topic}>
                     {topicStat.topic}
                 </TabsTrigger>
             ))}
          </TabsList>

          <TabsContent value={selectedTopic} className="space-y-8">
            {/* Overall Statistics */}
            <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-5 gap-4">
              <Card>
                <CardHeader className="pb-3">
                  <CardTitle className="text-sm font-medium text-muted-foreground">
                    Total Responses
                  </CardTitle>
                </CardHeader>
                <CardContent>
                  <div className="flex items-center gap-2">
                    <UsersIcon className="w-5 h-5 text-primary" />
                    <div className="text-3xl font-bold">
                      {overallStats.totalResponses}
                    </div>
                  </div>
                </CardContent>
              </Card>

              <Card>
                <CardHeader className="pb-3">
                  <CardTitle className="text-sm font-medium text-muted-foreground">
                    Binary Choices
                  </CardTitle>
                </CardHeader>
                <CardContent>
                  <div className="flex items-center gap-2">
                    <ClipboardListIcon className="w-5 h-5 text-primary" />
                    <div className="text-3xl font-bold">
                      {overallStats.binaryChoices}
                    </div>
                  </div>
                </CardContent>
              </Card>

              <Card>
                <CardHeader className="pb-3">
                  <CardTitle className="text-sm font-medium text-muted-foreground">
                    Ratings
                  </CardTitle>
                </CardHeader>
                <CardContent>
                  <div className="flex items-center gap-2">
                    <BarChart3Icon className="w-5 h-5 text-primary" />
                    <div className="text-3xl font-bold">
                      {overallStats.ratings}
                    </div>
                  </div>
                </CardContent>
              </Card>

              <Card>
                <CardHeader className="pb-3">
                  <CardTitle className="text-sm font-medium text-muted-foreground">
                    Rankings
                  </CardTitle>
                </CardHeader>
                <CardContent>
                  <div className="flex items-center gap-2">
                    <ClipboardListIcon className="w-5 h-5 text-primary" />
                    <div className="text-3xl font-bold">
                      {overallStats.rankings}
                    </div>
                  </div>
                </CardContent>
              </Card>

              <Card>
                <CardHeader className="pb-3">
                  <CardTitle className="text-sm font-medium text-muted-foreground">
                    Avg. Time (min)
                  </CardTitle>
                </CardHeader>
                <CardContent>
                  <div className="flex items-center gap-2">
                    <ClockIcon className="w-5 h-5 text-primary" />
                    <div className="text-3xl font-bold">
                      {overallStats.avgCompletionTime}
                    </div>
                  </div>
                </CardContent>
              </Card>
            </div>

            {/* Demographics */}
            <div>
              <h2 className="text-2xl font-bold mb-6">
                Respondent Demographics
              </h2>
              <div className="max-w-3xl mx-auto">
                <DemographicCarousel categories={demographicCategories} />
              </div>
            </div>

            {/* AMCE Analysis */}
            <div className="space-y-6">
              <div className="flex flex-col md:flex-row md:items-center justify-between gap-4">
                <div>
                  <h2 className="text-2xl font-bold mb-2">AMCE Analysis</h2>
                  <p className="text-muted-foreground">
                    Average Marginal Component Effect for each demographic attribute
                  </p>
                </div>
                <div className="w-full md:w-64">
                    <Select value={demographicFilter} onValueChange={setDemographicFilter}>
                        <SelectTrigger>
                            <SelectValue placeholder="Filter by Demographic" />
                        </SelectTrigger>
                        <SelectContent>
                            <SelectItem value="all">All Respondents</SelectItem>
                            {amce_filtered.map((f, idx) => (
                                <SelectItem key={idx} value={f.filter}>
                                    {f.filter}
                                </SelectItem>
                            ))}
                        </SelectContent>
                    </Select>
                </div>
              </div>

              <AMCEChart
                data={amceData}
                title={`${demographicFilter === 'all' ? 'Overall' : demographicFilter} AMCE - ${selectedTopic}`}
                height={600} // Increase height for more attributes
              />
            </div>

            {/* Attribute Selection Frequency */}
            <div className="space-y-6">
              <div>
                <h2 className="text-2xl font-bold mb-2">
                  Attribute Selection Frequency
                </h2>
                <p className="text-muted-foreground">
                  Which demographic attributes participants selected as most important
                </p>
              </div>

              <AttributeSelectionFrequency
                data={attrSelectionData}
                totalRespondents={overallStats.totalResponses}
              />
            </div>

            {/* Metric Space Visualization */}
            <div className="space-y-6">
              <div>
                <h2 className="text-2xl font-bold mb-2">
                  Metric Space Analysis
                </h2>
                <p className="text-muted-foreground">
                  Mahalanobis metric space fitted from ranking data, visualized using PCA 2D projection
                </p>
              </div>

              <MetricSpaceViz points={metricPoints} />

              <div className="grid grid-cols-1 md:grid-cols-2 gap-6 mt-6">
                <Card>
                  <CardHeader>
                    <CardTitle>Model Accuracy</CardTitle>
                    <CardDescription>
                      Train/Test split performance
                    </CardDescription>
                  </CardHeader>
                  <CardContent className="space-y-4">
                    <div className="space-y-2">
                      <div className="flex justify-between text-sm">
                        <span className="text-muted-foreground">
                          Training Accuracy
                        </span>
                        <span className="font-semibold">{(metric_space.train_results["train accuracy"] * 100).toFixed(1)}%</span>
                      </div>
                      <div className="h-2 bg-muted rounded-full overflow-hidden">
                        <div
                          className="h-full bg-primary"
                          style={{ width: `${metric_space.train_results["train accuracy"] * 100}%` }}
                        />
                      </div>
                    </div>
                    <div className="space-y-2">
                      <div className="flex justify-between text-sm">
                        <span className="text-muted-foreground">
                          Testing Accuracy
                        </span>
                        <span className="font-semibold">{(metric_space.train_results["test accuracy"] * 100).toFixed(1)}%</span>
                      </div>
                      <div className="h-2 bg-muted rounded-full overflow-hidden">
                        <div
                          className="h-full bg-chart-2"
                          style={{ width: `${metric_space.train_results["test accuracy"] * 100}%` }}
                        />
                      </div>
                    </div>
                  </CardContent>
                </Card>

                <Card>
                  <CardHeader>
                    <CardTitle>Metric Properties</CardTitle>
                    <CardDescription>
                      Learned metric space characteristics
                    </CardDescription>
                  </CardHeader>
                  <CardContent className="space-y-3">
                    <div className="flex justify-between text-sm">
                      <span className="text-muted-foreground">Data Points</span>
                      <span className="font-semibold">
                        {metric_space.points.length}
                      </span>
                    </div>
                     <div className="flex justify-between text-sm">
                      <span className="text-muted-foreground">
                        Distance Matrix Size
                      </span>
                      <span className="font-semibold">
                        {metric_space.distance_matrix.length}x{metric_space.distance_matrix.length}
                      </span>
                    </div>
                  </CardContent>
                </Card>
              </div>
            </div>
          </TabsContent>
        </Tabs>
      </div>
    </div>
  );
}
