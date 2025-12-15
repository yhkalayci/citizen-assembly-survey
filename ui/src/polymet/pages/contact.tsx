import { useState } from "react";
import { SiteNavigation } from "@/polymet/components/site-navigation";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Textarea } from "@/components/ui/textarea";
import { Label } from "@/components/ui/label";
import { MailIcon, CheckCircle2Icon, SendIcon } from "lucide-react";
import { submitContactMessage } from "@/lib/api";

export function Contact() {
  const [formData, setFormData] = useState({
    email: "",
    title: "",
    body: "",
  });
  const [isSubmitted, setIsSubmitted] = useState(false);
  const [isSubmitting, setIsSubmitting] = useState(false);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setIsSubmitting(true);

    try {
      await submitContactMessage({
        email: formData.email,
        subject: formData.title,
        message: formData.body,
      });

      // Show success message
      setIsSubmitted(true);

      // Reset form after 5 seconds
      setTimeout(() => {
        setIsSubmitted(false);
        setFormData({ email: "", title: "", body: "" });
      }, 5000);
    } catch (error) {
      console.error(error);
      // Optionally show error to user
    } finally {
      setIsSubmitting(false);
    }
  };

  const handleChange = (
    e: React.ChangeEvent<HTMLInputElement | HTMLTextAreaElement>
  ) => {
    setFormData((prev) => ({
      ...prev,
      [e.target.name]: e.target.value,
    }));
  };

  return (
    <div className="min-h-screen bg-background">
      <SiteNavigation />

      <div className="container mx-auto px-4 py-12 max-w-4xl">
        {/* Header */}
        <div className="mb-12 text-center">
          <div className="flex items-center justify-center gap-2 mb-4">
            <MailIcon className="w-8 h-8 text-primary" />

            <h1 className="text-4xl font-bold">Contact Us</h1>
          </div>
          <p className="text-lg text-muted-foreground max-w-2xl mx-auto">
            Have questions about the survey or our research? We'd love to hear
            from you. Send us your comments, inquiries, or feedback.
          </p>
        </div>

        {/* Contact Form */}
        <Card className="max-w-2xl mx-auto">
          <CardHeader>
            <CardTitle className="text-xl">Send us a message</CardTitle>
            <CardDescription className="text-base">
              Fill out the form below and we'll get back to you as soon as
              possible.
            </CardDescription>
          </CardHeader>
          <CardContent>
            {!isSubmitted ? (
              <form onSubmit={handleSubmit} className="space-y-6">
                {/* Email Field */}
                <div className="space-y-2">
                  <Label htmlFor="email">
                    Email Address <span className="text-destructive">*</span>
                  </Label>
                  <Input
                    id="email"
                    name="email"
                    type="email"
                    placeholder="your.email@example.com"
                    value={formData.email}
                    onChange={handleChange}
                    required
                    className="w-full"
                  />
                </div>

                {/* Title Field */}
                <div className="space-y-2">
                  <Label htmlFor="title">
                    Subject <span className="text-destructive">*</span>
                  </Label>
                  <Input
                    id="title"
                    name="title"
                    type="text"
                    placeholder="Brief description of your inquiry"
                    value={formData.title}
                    onChange={handleChange}
                    required
                    className="w-full"
                  />
                </div>

                {/* Body Field */}
                <div className="space-y-2">
                  <Label htmlFor="body">
                    Message <span className="text-destructive">*</span>
                  </Label>
                  <Textarea
                    id="body"
                    name="body"
                    placeholder="Please provide details about your inquiry or feedback..."
                    value={formData.body}
                    onChange={handleChange}
                    required
                    rows={8}
                    className="w-full resize-none"
                  />

                  <p className="text-sm text-muted-foreground">
                    {formData.body.length} characters
                  </p>
                </div>

                {/* Submit Button */}
                <Button
                  type="submit"
                  className="w-full gap-2"
                  disabled={isSubmitting}
                >
                  {isSubmitting ? (
                    <>
                      <div className="w-4 h-4 border-2 border-primary-foreground/30 border-t-primary-foreground rounded-full animate-spin" />
                      Sending...
                    </>
                  ) : (
                    <>
                      <SendIcon className="w-4 h-4" />
                      Send Message
                    </>
                  )}
                </Button>
              </form>
            ) : (
              // Success Message
              <div className="py-12 text-center space-y-6">
                <div className="flex justify-center">
                  <div className="w-20 h-20 rounded-full bg-primary/10 flex items-center justify-center">
                    <CheckCircle2Icon className="w-12 h-12 text-primary" />
                  </div>
                </div>
                <div className="space-y-2">
                  <h3 className="text-2xl font-bold">Thank You!</h3>
                  <p className="text-base text-muted-foreground">
                    Your message has been successfully sent. We'll review your
                    inquiry and get back to you as soon as possible.
                  </p>
                </div>
                <div className="pt-4">
                  <Button
                    variant="outline"
                    onClick={() => {
                      setIsSubmitted(false);
                      setFormData({ email: "", title: "", body: "" });
                    }}
                  >
                    Send Another Message
                  </Button>
                </div>
              </div>
            )}
          </CardContent>
        </Card>

        {/* Additional Contact Info */}
        <div className="mt-12 max-w-2xl mx-auto">
          <Card className="bg-muted/50 border-none">
            <CardContent className="p-6">
              <h3 className="text-lg font-semibold mb-3">
                Alternative Contact Methods
              </h3>
              <div className="space-y-2 text-base text-muted-foreground">
                <p>
                  <strong>Research Team Email:</strong>{" "}
                  <a
                    href="mailto:research@example.edu"
                    className="text-primary hover:underline"
                  >
                    research@example.edu
                  </a>
                </p>
                <p>
                  <strong>Response Time:</strong> We typically respond within
                  2-3 business days
                </p>
                <p>
                  <strong>Office Hours:</strong> Monday - Friday, 9:00 AM - 5:00
                  PM EST
                </p>
              </div>
            </CardContent>
          </Card>
        </div>
      </div>
    </div>
  );
}
