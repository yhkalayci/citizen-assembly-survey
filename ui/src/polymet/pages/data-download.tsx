import { useState } from "react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Textarea } from "@/components/ui/textarea";
import { Checkbox } from "@/components/ui/checkbox";
import { Label } from "@/components/ui/label";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import {
  CheckCircle2Icon,
  DownloadIcon,
  ShieldCheckIcon,
  ArrowLeftIcon,
} from "lucide-react";
import { Link } from "react-router-dom";

export function DataDownload() {
  const [formData, setFormData] = useState({
    fullName: "",
    email: "",
    institution: "",
    projectDescription: "",
    dataUsage: "",
    termsAccepted: false,
  });

  const [isSubmitted, setIsSubmitted] = useState(false);
  const [isSubmitting, setIsSubmitting] = useState(false);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();

    if (!formData.termsAccepted) {
      alert("Please accept the terms of use to continue");
      return;
    }

    setIsSubmitting(true);

    // Simulate API call
    await new Promise((resolve) => setTimeout(resolve, 1500));

    console.log("Data request submitted:", formData);
    setIsSubmitted(true);
    setIsSubmitting(false);
  };

  const handleChange = (field: string, value: string | boolean) => {
    setFormData((prev) => ({ ...prev, [field]: value }));
  };

  if (isSubmitted) {
    return (
      <div className="min-h-screen bg-background flex items-center justify-center p-4">
        <Card className="max-w-2xl w-full">
          <CardHeader className="text-center pb-6">
            <div className="mx-auto w-16 h-16 bg-primary/10 rounded-full flex items-center justify-center mb-4">
              <CheckCircle2Icon className="w-10 h-10 text-primary" />
            </div>
            <CardTitle className="text-2xl">Request Received!</CardTitle>
            <CardDescription className="text-base">
              Thank you for your interest in our research data
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            <div className="bg-muted/50 rounded-lg p-6 space-y-3">
              <p className="text-sm">
                Your data access request has been successfully submitted. Our
                research team will review your application and respond to your
                request within 3-5 business days.
              </p>
              <p className="text-sm">
                We will send a confirmation email to{" "}
                <span className="font-semibold">{formData.email}</span> with
                further instructions.
              </p>
            </div>

            <div className="pt-4 space-y-2">
              <h4 className="font-semibold text-sm">What happens next?</h4>
              <ul className="space-y-2 text-sm text-muted-foreground">
                <li className="flex items-start gap-2">
                  <span className="text-primary mt-0.5">1.</span>
                  <span>
                    Our team reviews your application and project description
                  </span>
                </li>
                <li className="flex items-start gap-2">
                  <span className="text-primary mt-0.5">2.</span>
                  <span>
                    We verify your institutional affiliation and research
                    purpose
                  </span>
                </li>
                <li className="flex items-start gap-2">
                  <span className="text-primary mt-0.5">3.</span>
                  <span>
                    You receive an email with download instructions or
                    additional requirements
                  </span>
                </li>
              </ul>
            </div>

            <div className="pt-4">
              <Button
                onClick={
                  () =>
                    console.warn(
                      'Prevented assignment: `window.location.href = "/"`'
                    ) /*TODO: Do not use window.location for navigation. Use react-router instead.*/
                }
                className="w-full"
              >
                Return to Home
              </Button>
            </div>
          </CardContent>
        </Card>
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-background">
      <div className="container mx-auto px-4 py-12 max-w-4xl">
        {/* Back Button */}
        <div className="mb-6">
          <Button variant="ghost" asChild>
            <Link to="/" className="flex items-center gap-2">
              <ArrowLeftIcon className="w-4 h-4" />
              Back to Landing Page
            </Link>
          </Button>
        </div>

        {/* Header */}
        <div className="text-center mb-12">
          <div className="inline-flex items-center justify-center w-16 h-16 bg-primary/10 rounded-full mb-4">
            <DownloadIcon className="w-8 h-8 text-primary" />
          </div>
          <h1 className="text-4xl font-bold mb-3">Data Access Request</h1>
          <p className="text-lg text-muted-foreground">
            Request access to the Citizen Assembly Representation Survey dataset
          </p>
        </div>

        {/* Terms of Use */}
        <Card className="mb-8">
          <CardHeader>
            <div className="flex items-center gap-2">
              <ShieldCheckIcon className="w-5 h-5 text-primary" />

              <CardTitle>Terms of Use</CardTitle>
            </div>
            <CardDescription>
              Please read and accept these terms before requesting data access
            </CardDescription>
          </CardHeader>
          <CardContent>
            <div className="bg-muted/50 rounded-lg p-6 max-h-96 overflow-y-auto space-y-4 text-sm">
              <div>
                <h4 className="font-semibold mb-2">1. Data Usage</h4>
                <p className="text-muted-foreground">
                  The dataset is provided solely for academic research and
                  educational purposes. Commercial use, redistribution, or sale
                  of the data is strictly prohibited without explicit written
                  permission from the research team.
                </p>
              </div>

              <div>
                <h4 className="font-semibold mb-2">2. Attribution</h4>
                <p className="text-muted-foreground">
                  Any publications, presentations, or reports using this data
                  must properly cite the original research and acknowledge the
                  data source. A citation format will be provided upon data
                  access approval.
                </p>
              </div>

              <div>
                <h4 className="font-semibold mb-2">
                  3. Privacy and Confidentiality
                </h4>
                <p className="text-muted-foreground">
                  All data has been anonymized to protect participant privacy.
                  You agree not to attempt to re-identify individuals or link
                  this data with other datasets for identification purposes.
                </p>
              </div>

              <div>
                <h4 className="font-semibold mb-2">4. Data Integrity</h4>
                <p className="text-muted-foreground">
                  You agree to use the data as provided and not modify,
                  manipulate, or misrepresent the data in ways that could lead
                  to misleading conclusions or harm the integrity of the
                  research.
                </p>
              </div>

              <div>
                <h4 className="font-semibold mb-2">
                  5. Sharing and Redistribution
                </h4>
                <p className="text-muted-foreground">
                  The data may not be shared with third parties without prior
                  approval. Collaborators must submit their own data access
                  requests. You are responsible for ensuring secure storage of
                  the data.
                </p>
              </div>

              <div>
                <h4 className="font-semibold mb-2">
                  6. Reporting Requirements
                </h4>
                <p className="text-muted-foreground">
                  Users are encouraged to share publications or findings derived
                  from this data with the research team. We may request updates
                  on how the data is being used for our records.
                </p>
              </div>

              <div>
                <h4 className="font-semibold mb-2">7. Liability</h4>
                <p className="text-muted-foreground">
                  The data is provided "as is" without warranties. The research
                  team is not liable for any consequences arising from the use
                  or misuse of the data.
                </p>
              </div>

              <div>
                <h4 className="font-semibold mb-2">8. Termination</h4>
                <p className="text-muted-foreground">
                  The research team reserves the right to revoke data access if
                  these terms are violated. Upon termination, you must delete
                  all copies of the data in your possession.
                </p>
              </div>
            </div>
          </CardContent>
        </Card>

        {/* Application Form */}
        <Card>
          <CardHeader>
            <CardTitle>Data Access Application</CardTitle>
            <CardDescription>
              Please provide information about yourself and your research
              project
            </CardDescription>
          </CardHeader>
          <CardContent>
            <form onSubmit={handleSubmit} className="space-y-6">
              <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
                <div className="space-y-2">
                  <Label htmlFor="fullName">Full Name *</Label>
                  <Input
                    id="fullName"
                    placeholder="John Doe"
                    value={formData.fullName}
                    onChange={(e) => handleChange("fullName", e.target.value)}
                    required
                  />
                </div>

                <div className="space-y-2">
                  <Label htmlFor="email">Email Address *</Label>
                  <Input
                    id="email"
                    type="email"
                    placeholder="john.doe@university.edu"
                    value={formData.email}
                    onChange={(e) => handleChange("email", e.target.value)}
                    required
                  />
                </div>
              </div>

              <div className="space-y-2">
                <Label htmlFor="institution">Institution/Organization *</Label>
                <Input
                  id="institution"
                  placeholder="University of Example"
                  value={formData.institution}
                  onChange={(e) => handleChange("institution", e.target.value)}
                  required
                />
              </div>

              <div className="space-y-2">
                <Label htmlFor="projectDescription">
                  Project Description *
                </Label>
                <Textarea
                  id="projectDescription"
                  placeholder="Please describe your research project, including objectives, methodology, and expected outcomes..."
                  value={formData.projectDescription}
                  onChange={(e) =>
                    handleChange("projectDescription", e.target.value)
                  }
                  rows={5}
                  required
                  className="resize-none"
                />

                <p className="text-xs text-muted-foreground">
                  Minimum 100 characters
                </p>
              </div>

              <div className="space-y-2">
                <Label htmlFor="dataUsage">How will the data be used? *</Label>
                <Textarea
                  id="dataUsage"
                  placeholder="Describe specifically how you plan to use this dataset in your research..."
                  value={formData.dataUsage}
                  onChange={(e) => handleChange("dataUsage", e.target.value)}
                  rows={4}
                  required
                  className="resize-none"
                />
              </div>

              <div className="flex items-start space-x-3 p-4 bg-muted/50 rounded-lg">
                <Checkbox
                  id="terms"
                  checked={formData.termsAccepted}
                  onCheckedChange={(checked) =>
                    handleChange("termsAccepted", checked as boolean)
                  }
                />

                <div className="space-y-1">
                  <Label
                    htmlFor="terms"
                    className="text-sm font-medium leading-none cursor-pointer"
                  >
                    I accept the terms of use *
                  </Label>
                  <p className="text-sm text-muted-foreground">
                    By checking this box, you agree to abide by all terms and
                    conditions outlined above
                  </p>
                </div>
              </div>

              <div className="flex gap-4">
                <Button
                  type="submit"
                  disabled={!formData.termsAccepted || isSubmitting}
                  className="flex-1"
                >
                  {isSubmitting ? "Submitting..." : "Submit Request"}
                </Button>
                <Button
                  type="button"
                  variant="outline"
                  onClick={
                    () =>
                      console.warn(
                        "Prevented function call: `window.history.back()`"
                      ) /*TODO: Do not use window.history for navigation. Use react-router instead.*/
                  }
                >
                  Cancel
                </Button>
              </div>
            </form>
          </CardContent>
        </Card>

        <div className="mt-8 text-center text-sm text-muted-foreground">
          <p>
            Questions about data access? Contact us at{" "}
            <a
              href="mailto:research@example.edu"
              className="text-primary hover:underline"
            >
              research@example.edu
            </a>
          </p>
        </div>
      </div>
    </div>
  );
}
