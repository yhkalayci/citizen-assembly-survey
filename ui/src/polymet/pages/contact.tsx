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
import {
  AlertDialog,
  AlertDialogAction,
  AlertDialogCancel,
  AlertDialogContent,
  AlertDialogDescription,
  AlertDialogFooter,
  AlertDialogHeader,
  AlertDialogTitle,
} from "@/components/ui/alert-dialog";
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
  
  // Controls the visibility of the Yes/No dialog
  const [showEmailWarning, setShowEmailWarning] = useState(false);

  /**
   * Actual API call logic. 
   * This is called directly if email exists, 
   * or called from the "Yes" button in the dialog.
   */
  const performSubmission = async () => {
    setIsSubmitting(true);
    try {
      await submitContactMessage({
        email: formData.email.trim() || undefined,
        subject: formData.title,
        message: formData.body,
      });

      setIsSubmitted(true);

      // Reset form and success state after 5 seconds
      setTimeout(() => {
        setIsSubmitted(false);
        setFormData({ email: "", title: "", body: "" });
      }, 5000);
    } catch (error) {
      console.error("Submission error:", error);
    } finally {
      setIsSubmitting(false);
      setShowEmailWarning(false);
    }
  };

  /**
   * Handle the initial form submission click.
   * If email is missing, show the Yes/No dialog.
   */
  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();

    if (!formData.email.trim()) {
      setShowEmailWarning(true);
    } else {
      performSubmission();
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

      {/* CUSTOM YES/NO ALERT DIALOG */}
      <AlertDialog open={showEmailWarning} onOpenChange={setShowEmailWarning}>
        <AlertDialogContent>
          <AlertDialogHeader>
            <AlertDialogTitle>Submit without an email?</AlertDialogTitle>
            <AlertDialogDescription>
              You are about to submit your message without providing an email address.  Providing an email is optional, but without one we will not be able to contact you. Do you wish to proceed without entering your email?
            </AlertDialogDescription>
          </AlertDialogHeader>
          <AlertDialogFooter>
            {/* NO OPTION */}
            <AlertDialogCancel>No, let me add it</AlertDialogCancel>
            {/* YES OPTION */}
            <AlertDialogAction onClick={performSubmission}>
              Yes, send anyway
            </AlertDialogAction>
          </AlertDialogFooter>
        </AlertDialogContent>
      </AlertDialog>

      <div className="container mx-auto px-4 py-12 max-w-4xl">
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
                {/* Email Field - Optional */}
                <div className="space-y-2">
                  <Label htmlFor="email">
                    Email Address <span className="text-muted-foreground font-normal">(Optional)</span>
                  </Label>
                  <Input
                    id="email"
                    name="email"
                    type="email"
                    placeholder="your.email@example.com"
                    value={formData.email}
                    onChange={handleChange}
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
                  <p className="text-sm text-muted-foreground text-right">
                    {formData.body.length} characters
                  </p>
                </div>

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
      </div>
    </div>
  );
}