import { SiteNavigation } from "@/polymet/components/site-navigation";
import { Card, CardContent } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { ExternalLinkIcon, BuildingIcon } from "lucide-react";
import eviJpg from "@/assets/evi.jpg";
import yusufJpg from "@/assets/yusuf.jpg";
import vasilisJpg from "@/assets/vasilis.jpg";
import nickJpg from "@/assets/nick2.jpg";

interface TeamMember {
  name: string;
  role: string;
  photo: string;
  website?: string;
  institution: string;
}

interface Institution {
  name: string;
  logo: string;
  website: string;
}

export function Team() {
  // Institution data
  const institutions: Institution[] = [
    {
      name: "USC - University of Southern California",
      logo: "https://assets.polymet.ai/miniature-coffee-818336",
      website: "https://www.usc.edu",
    },
    {
      name: "Sortition Foundation",
      logo: "https://assets.polymet.ai/scornful-pink-998888",
      website: "https://www.sortitionfoundation.org",
    },
  ];

  // Team members data
  const teamMembers: TeamMember[] = [
    {
      name: "Dr. Evi Micha",
      role: "Assistant Professor",
      photo: eviJpg,
      website: "https://evi-micha.github.io/",
      institution: "USC - University of Southern California",
    },
    {
      name: "Yusuf Hakan Kalayci",
      role: "PhD student",
      photo: yusufJpg,
      website: "https://yhkalayci.github.io/",
      institution: "USC - University of Southern California",
    },
    {
      name: "Vasilis Varsamis",
      role: "PhD student",
      photo: vasilisJpg,
      website: "https://vasilisvar00.github.io/vasilisvarsamis/",
      institution: "USC - University of Southern California",
    },
     {
       name: "Dr. Nick Gill",
       role: "Chief Technical Project Manager",
       photo: nickJpg,
       website: "https://www.sortitionfoundation.org/nick_gill",
       institution: "Sortition Foundation",
     },
  ];

  // Acknowledgements
  const acknowledgements: string[] = [
    "Ryan Li - Undergraduate Research Assistant, USC",
    "David Kempe - Professor, USC",
  ];

  return (
    <div className="min-h-screen bg-background">
      <SiteNavigation />

      <div className="container mx-auto px-4 py-12 max-w-7xl">
        {/* Header */}
        {/* <div className="mb-12 text-center">
          <h1 className="text-4xl font-bold mb-4">Research Team</h1>
          <p className="text-lg text-muted-foreground max-w-3xl mx-auto">
            Our interdisciplinary team of researchers is dedicated to
            understanding how demographic representation influences the effectiveness
            of citizens' assemblies.
          </p>
        </div> */}

        {/* Institutions Section */}
        <div className="mb-16">
          <div className="flex items-center justify-center gap-2 mb-8">
            <BuildingIcon className="w-6 h-6 text-primary" />

            <h2 className="text-2xl font-bold">A collaboration between </h2>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 gap-8 max-w-4xl mx-auto">
            {institutions.map((institution, index) => (
              <a
                key={index}
                href={institution.website}
                target="_blank"
                rel="noopener noreferrer"
                className="group"
              >
                <Card className="transition-all hover:shadow-lg hover:border-primary/50">
                  <CardContent className="p-8 flex flex-col h-[320px]">
                    <div className="flex-1 flex items-center justify-center w-full">
                      <div
                        className={`flex items-center justify-center ${
                          institution.name === "Sortition Foundation"
                            ? "w-[168px] h-[168px]"
                            : "w-[280px] h-[168px]"
                        }`}
                      >
                        <img
                          src={institution.logo}
                          alt={institution.name}
                          className="max-w-full max-h-full object-contain"
                        />
                      </div>
                    </div>
                    <div className="flex flex-col items-center gap-2 pt-6">
                      <h3 className="text-center font-semibold group-hover:text-primary transition-colors">
                        {institution.name}
                      </h3>
                      <ExternalLinkIcon className="w-4 h-4 text-muted-foreground group-hover:text-primary transition-colors" />
                    </div>
                  </CardContent>
                </Card>
              </a>
            ))}
          </div>
        </div>

        {/* Team Members Section */}
        <div>
          <h2 className="text-2xl font-bold mb-8 text-center">Team Members</h2>

          <div className="grid grid-cols-1 md:grid-cols-2 gap-6 max-w-4xl mx-auto">
            {teamMembers.map((member, index) => (
              <Card
                key={index}
                className="overflow-hidden hover:shadow-lg transition-shadow"
              >
                <CardContent className="p-6">
                  <div className="flex flex-col items-center text-center gap-4">
                    {/* Photo */}
                    <div className="w-32 h-32 rounded-full overflow-hidden bg-muted">
                      <img
                        src={member.photo}
                        alt={member.name}
                        className="w-full h-full object-cover"
                      />
                    </div>

                    {/* Info */}
                    <div className="space-y-2">
                      <h3 className="text-xl font-semibold">{member.name}</h3>
                      <p className="text-base text-primary font-medium">
                        {member.role}
                      </p>
                      <p className="text-base text-muted-foreground">
                        {member.institution}
                      </p>
                    </div>

                    {/* Website Link */}
                    {member.website && (
                      <a
                        href={member.website}
                        target="_blank"
                        rel="noopener noreferrer"
                        className="w-full"
                      >
                        <Button
                          variant="outline"
                          size="sm"
                          className="w-full gap-2"
                        >
                          <ExternalLinkIcon className="w-4 h-4" />
                          Visit Website
                        </Button>
                      </a>
                    )}
                  </div>
                </CardContent>
              </Card>
            ))}
          </div>
        </div>

        {/* Acknowledgements Section */}
        <div className="mt-16">
          <h2 className="text-2xl font-bold mb-8 text-center">
            Acknowledgements
          </h2>
          <Card className="max-w-4xl mx-auto">
            <CardContent className="p-8">
              <p className="text-muted-foreground mb-6 text-center">
                We would like to thank the following individuals for their
                valuable contributions to this research:
              </p>
              <ul className="space-y-3">
                {acknowledgements.map((person, index) => (
                  <li
                    key={index}
                    className="text-foreground flex items-center gap-3 justify-center"
                  >
                    <span className="w-2 h-2 rounded-full bg-primary flex-shrink-0"></span>
                    <span>{person}</span>
                  </li>
                ))}
              </ul>
            </CardContent>
          </Card>
        </div>

        {/* Grants Section */}
        {/*<div className="mt-16 text-center">
          <Card className="bg-muted/50 border-none">
            <CardContent className="p-8">
              <p className="text-muted-foreground">
                This research is supported by grants from University of Southern California.
              </p>
            </CardContent>
          </Card>
        </div>*/}
      </div>
    </div>
  );
}
