import { ReactNode } from "react";

interface SurveyLayoutProps {
  children: ReactNode;
}

export function SurveyLayout({ children }: SurveyLayoutProps) {
  return (
    <div className="min-h-screen bg-background">
      <header className="border-b border-border bg-card/50 backdrop-blur-sm sticky top-0 z-50">
        <div className="container mx-auto px-6 py-4">
          <div className="flex items-center justify-between">
            <h1 className="text-lg font-semibold">Citizens' Assembly Survey</h1>
            <div className="text-sm text-muted-foreground">
              Academic Research
            </div>
          </div>
        </div>
      </header>

      <main className="container mx-auto">{children}</main>

      <footer className="border-t border-border mt-12">
        <div className="container mx-auto px-6 py-6">
          <div className="text-center text-sm text-muted-foreground">
            <p>© 2026 Citizens' Assembly Representation Research</p>
            <p className="mt-1">
              All responses are confidential and used for academic purposes only
            </p>
          </div>
        </div>
      </footer>
    </div>
  );
}
