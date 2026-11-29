import Link from "next/link";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { BookOpen, Search, Upload, CheckCircle, ArrowRight, Shield, Zap, Layout } from "lucide-react";

export default function LandingPage() {
  return (
    <div className="min-h-screen bg-background">
      {/* Navbar */}
      <nav className="border-b border-border bg-card">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
          <div className="flex justify-between items-center h-16">
            <div className="flex items-center gap-2">
              <BookOpen className="h-8 w-8 text-primary" />
              <span className="text-xl font-bold text-primary">Smart Academic Hub</span>
            </div>
            <div className="hidden md:flex items-center gap-6">
              <Link href="#features" className="text-text-secondary hover:text-foreground transition-colors">
                Fonctionnalités
              </Link>
              <Link href="#how-it-works" className="text-text-secondary hover:text-foreground transition-colors">
                Comment ça fonctionne
              </Link>
              <Link href="#about" className="text-text-secondary hover:text-foreground transition-colors">
                À propos
              </Link>
            </div>
            <div className="flex items-center gap-3">
              <Link href="/login">
                <Button>Se connecter</Button>
              </Link>
            </div>
          </div>
        </div>
      </nav>

      {/* Hero Section */}
      <section className="py-20 px-4">
        <div className="max-w-7xl mx-auto">
          <div className="text-center max-w-3xl mx-auto">
            <h1 className="text-4xl md:text-5xl font-bold text-foreground mb-6">
              Tous vos supports pédagogiques, au même endroit.
            </h1>
            <p className="text-xl text-text-secondary mb-8">
              Une plateforme intelligente pour organiser, retrouver et partager les ressources académiques plus simplement.
            </p>
            <div className="flex flex-col sm:flex-row gap-4 justify-center">
              <Link href="/login">
                <Button size="lg" className="text-lg">
                  Se connecter
                  <ArrowRight className="ml-2 h-5 w-5" />
                </Button>
              </Link>
              <Link href="#features">
                <Button size="lg" variant="outline" className="text-lg">
                  Découvrir la plateforme
                </Button>
              </Link>
            </div>
          </div>

          {/* Dashboard Preview */}
          <div className="mt-16">
            <Card className="border-2 shadow-lg">
              <CardContent className="p-0">
                <div className="bg-muted p-4 rounded-t-lg border-b border-border">
                  <div className="flex items-center gap-2">
                    <div className="w-3 h-3 rounded-full bg-red-500" />
                    <div className="w-3 h-3 rounded-full bg-yellow-500" />
                    <div className="w-3 h-3 rounded-full bg-green-500" />
                  </div>
                </div>
                <div className="p-8 bg-gradient-to-br from-primary/5 to-secondary/5">
                  <div className="grid grid-cols-4 gap-4">
                    <div className="col-span-1 space-y-3">
                      <div className="h-8 bg-primary/20 rounded" />
                      <div className="space-y-2">
                        {[1, 2, 3, 4, 5].map((i) => (
                          <div key={i} className="h-6 bg-muted rounded" />
                        ))}
                      </div>
                    </div>
                    <div className="col-span-3 space-y-4">
                      <div className="h-12 bg-primary/20 rounded" />
                      <div className="grid grid-cols-4 gap-4">
                        {[1, 2, 3, 4].map((i) => (
                          <div key={i} className="h-24 bg-card border border-border rounded p-3">
                            <div className="h-4 bg-muted rounded mb-2" />
                            <div className="h-3 bg-muted/50 rounded" />
                          </div>
                        ))}
                      </div>
                      <div className="h-48 bg-card border border-border rounded p-4">
                        <div className="h-4 bg-muted rounded mb-3" />
                        <div className="space-y-2">
                          {[1, 2, 3].map((i) => (
                            <div key={i} className="h-8 bg-muted/50 rounded" />
                          ))}
                        </div>
                      </div>
                    </div>
                  </div>
                </div>
              </CardContent>
            </Card>
          </div>
        </div>
      </section>

      {/* Features Section */}
      <section id="features" className="py-20 px-4 bg-muted/30">
        <div className="max-w-7xl mx-auto">
          <div className="text-center mb-12">
            <h2 className="text-3xl font-bold text-foreground mb-4">Fonctionnalités</h2>
            <p className="text-text-secondary max-w-2xl mx-auto">
              Découvrez comment Smart Academic Hub simplifie la gestion des ressources académiques
            </p>
          </div>

          <div className="grid md:grid-cols-2 lg:grid-cols-4 gap-6">
            <Card>
              <CardContent className="p-6">
                <div className="h-12 w-12 rounded-lg bg-primary/10 flex items-center justify-center mb-4">
                  <Layout className="h-6 w-6 text-primary" />
                </div>
                <h3 className="font-semibold mb-2">Ressources centralisées</h3>
                <p className="text-sm text-text-secondary">
                  Tous vos cours, TD, TP et projets au même endroit, organisés par module
                </p>
              </CardContent>
            </Card>

            <Card>
              <CardContent className="p-6">
                <div className="h-12 w-12 rounded-lg bg-primary/10 flex items-center justify-center mb-4">
                  <Search className="h-6 w-6 text-primary" />
                </div>
                <h3 className="font-semibold mb-2">Recherche intelligente</h3>
                <p className="text-sm text-text-secondary">
                  Trouvez rapidement n'importe quel document grâce à la recherche sémantique
                </p>
              </CardContent>
            </Card>

            <Card>
              <CardContent className="p-6">
                <div className="h-12 w-12 rounded-lg bg-primary/10 flex items-center justify-center mb-4">
                  <Zap className="h-6 w-6 text-primary" />
                </div>
                <h3 className="font-semibold mb-2">Classification automatique</h3>
                <p className="text-sm text-text-secondary">
                  L'IA classe automatiquement vos documents par module et type de ressource
                </p>
              </CardContent>
            </Card>

            <Card>
              <CardContent className="p-6">
                <div className="h-12 w-12 rounded-lg bg-primary/10 flex items-center justify-center mb-4">
                  <CheckCircle className="h-6 w-6 text-primary" />
                </div>
                <h3 className="font-semibold mb-2">Validation par professeurs</h3>
                <p className="text-sm text-text-secondary">
                  Les professeurs peuvent valider et corriger les classifications avant publication
                </p>
              </CardContent>
            </Card>
          </div>
        </div>
      </section>

      {/* How it works */}
      <section id="how-it-works" className="py-20 px-4">
        <div className="max-w-7xl mx-auto">
          <div className="text-center mb-12">
            <h2 className="text-3xl font-bold text-foreground mb-4">Comment ça fonctionne ?</h2>
            <p className="text-text-secondary max-w-2xl mx-auto">
              Un processus simple pour profiter de toutes les fonctionnalités
            </p>
          </div>

          <div className="grid md:grid-cols-3 gap-8">
            <div className="text-center">
              <div className="h-16 w-16 rounded-full bg-primary/10 flex items-center justify-center mx-auto mb-4">
                <span className="text-2xl font-bold text-primary">1</span>
              </div>
              <h3 className="font-semibold mb-2">Connectez-vous</h3>
              <p className="text-sm text-text-secondary">
                Accédez à la plateforme avec votre compte étudiant ou professeur
              </p>
            </div>

            <div className="text-center">
              <div className="h-16 w-16 rounded-full bg-primary/10 flex items-center justify-center mx-auto mb-4">
                <span className="text-2xl font-bold text-primary">2</span>
              </div>
              <h3 className="font-semibold mb-2">Explorez les ressources</h3>
              <p className="text-sm text-text-secondary">
                Parcousez les documents de vos modules ou utilisez la recherche intelligente
              </p>
            </div>

            <div className="text-center">
              <div className="h-16 w-16 rounded-full bg-primary/10 flex items-center justify-center mx-auto mb-4">
                <span className="text-2xl font-bold text-primary">3</span>
              </div>
              <h3 className="font-semibold mb-2">Professeurs : déposez</h3>
              <p className="text-sm text-text-secondary">
                Uploadez vos documents, l'IA les classe automatiquement pour vous
              </p>
            </div>
          </div>
        </div>
      </section>

      {/* About / Footer */}
      <footer id="about" className="py-12 px-4 border-t border-border bg-muted/30">
        <div className="max-w-7xl mx-auto">
          <div className="grid md:grid-cols-3 gap-8 mb-8">
            <div>
              <div className="flex items-center gap-2 mb-4">
                <BookOpen className="h-6 w-6 text-primary" />
                <span className="font-bold text-primary">Smart Academic Hub</span>
              </div>
              <p className="text-sm text-text-secondary">
                Plateforme de gestion des ressources pédagogiques
              </p>
            </div>

            <div>
              <h4 className="font-semibold mb-4">Liens</h4>
              <ul className="space-y-2 text-sm text-text-secondary">
                <li>
                  <Link href="#features" className="hover:text-foreground">
                    Fonctionnalités
                  </Link>
                </li>
                <li>
                  <Link href="#how-it-works" className="hover:text-foreground">
                    Comment ça fonctionne
                  </Link>
                </li>
                <li>
                  <Link href="/login" className="hover:text-foreground">
                    Connexion
                  </Link>
                </li>
              </ul>
            </div>

            <div>
              <h4 className="font-semibold mb-4">Projet académique</h4>
              <p className="text-sm text-text-secondary">
                Ce projet est réalisé à des fins éducatives. Il n'est pas affilié officiellement à EMSI.
              </p>
            </div>
          </div>

          <div className="pt-8 border-t border-border text-center text-sm text-text-secondary">
            <p>© 2024 Smart Academic Hub. Projet académique.</p>
          </div>
        </div>
      </footer>
    </div>
  );
}
