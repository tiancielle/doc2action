"use client";

import { useState } from "react";
import { DashboardLayout } from "@/components/layout/dashboard-layout";
import { Card, CardContent } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Badge } from "@/components/ui/badge";
import { searchResources } from "@/services/search-service";
import { SearchResult } from "@/lib/types";
import { Search as SearchIcon, Sparkles, FileText, ArrowRight } from "lucide-react";
import { formatResourceType, formatDate } from "@/lib/utils";
import Link from "next/link";
import { toast } from "sonner";

const EXAMPLE_QUERIES = [
  "Les TP du module Machine Learning",
  "Le cours sur les réseaux de neurones",
  "Les supports sur le traitement d'image",
  "Les documents concernant la classification",
];

export default function SearchPage() {
  const [query, setQuery] = useState("");
  const [results, setResults] = useState<SearchResult[]>([]);
  const [isSearching, setIsSearching] = useState(false);
  const [hasSearched, setHasSearched] = useState(false);

  const handleSearch = async (searchQuery: string) => {
    if (!searchQuery.trim()) return;

    setIsSearching(true);
    setHasSearched(true);

    try {
      const searchResults = await searchResources(searchQuery);
      setResults(searchResults);

      if (searchResults.length === 0) {
        toast.info("Aucun résultat trouvé pour cette recherche");
      } else {
        toast.success(`${searchResults.length} résultat(s) trouvé(s)`);
      }
    } catch (error) {
      toast.error("Erreur lors de la recherche");
    } finally {
      setIsSearching(false);
    }
  };

  const handleExampleClick = (example: string) => {
    setQuery(example);
    handleSearch(example);
  };

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    handleSearch(query);
  };

  return (
    <DashboardLayout
      title="Recherche intelligente"
      subtitle="Décrivez le document que vous recherchez, même si vous ne connaissez pas son titre exact."
    >
      <div className="max-w-4xl mx-auto">
        <Card className="mb-8">
          <CardContent className="p-6">
            <form onSubmit={handleSubmit} className="space-y-4">
              <div className="relative">
                <SearchIcon className="absolute left-4 top-1/2 -translate-y-1/2 h-5 w-5 text-text-secondary" />
                <Input
                  placeholder="Ex. : Je cherche le TP sur les SVM du module Machine Learning"
                  value={query}
                  onChange={(e) => setQuery(e.target.value)}
                  className="pl-12 h-12 text-lg"
                />
              </div>

              <div className="flex gap-2">
                <Button type="submit" size="lg" disabled={isSearching}>
                  {isSearching ? "Recherche en cours..." : "Rechercher"}
                </Button>
                {query && (
                  <Button
                    type="button"
                    variant="outline"
                    size="lg"
                    onClick={() => {
                      setQuery("");
                      setResults([]);
                      setHasSearched(false);
                    }}
                  >
                    Effacer
                  </Button>
                )}
              </div>
            </form>

            {!hasSearched && (
              <div className="mt-6">
                <p className="text-sm text-text-secondary mb-3">Exemples de recherches :</p>
                <div className="flex flex-wrap gap-2">
                  {EXAMPLE_QUERIES.map((example) => (
                    <Button
                      key={example}
                      variant="outline"
                      size="sm"
                      onClick={() => handleExampleClick(example)}
                      className="text-sm"
                    >
                      {example}
                    </Button>
                  ))}
                </div>
              </div>
            )}
          </CardContent>
        </Card>

        <div className="mb-4 flex items-center gap-2 text-sm text-text-secondary">
          <Sparkles className="h-4 w-4" />
          <span>
            Prototype de recherche sémantique - Les résultats sont simulés pour la démo
          </span>
        </div>

        {hasSearched && (
          <div className="space-y-4">
            {results.length === 0 ? (
              <Card>
                <CardContent className="p-12 text-center">
                  <SearchIcon className="h-12 w-12 mx-auto mb-4 text-text-secondary" />
                  <h3 className="text-lg font-medium mb-2">Aucun résultat</h3>
                  <p className="text-text-secondary">
                    Aucun document ne correspond à votre recherche. Essayez d'autres termes.
                  </p>
                </CardContent>
              </Card>
            ) : (
              <>
                <p className="text-sm text-text-secondary">
                  {results.length} résultat(s) trouvé(s)
                </p>

                {results.map((result) => (
                  <Card key={result.resource.id}>
                    <CardContent className="p-4">
                      <div className="flex items-start gap-4">
                        <div className="flex-shrink-0">
                          <div className="h-10 w-10 rounded bg-primary/10 flex items-center justify-center">
                            <FileText className="h-5 w-5 text-primary" />
                          </div>
                        </div>

                        <div className="flex-1 min-w-0">
                          <Link
                            href={`/resources/${result.resource.id}`}
                            className="font-medium hover:text-primary transition-colors"
                          >
                            {result.resource.title}
                          </Link>

                          <div className="flex flex-wrap items-center gap-2 mt-2">
                            <Badge variant="secondary" className="text-xs">
                              {result.resource.moduleId}
                            </Badge>
                            <Badge variant="outline" className="text-xs">
                              {formatResourceType(result.resource.resourceType)}
                            </Badge>
                            <Badge
                              variant={result.matchType === "semantic" ? "secondary" : "outline"}
                              className="text-xs"
                            >
                              {result.matchType === "semantic" ? "Recherche sémantique" : "Recherche par mots-clés"}
                            </Badge>
                          </div>

                          <p className="text-sm text-text-secondary mt-2 line-clamp-2">
                            {result.snippet}
                          </p>

                          <div className="flex items-center gap-4 mt-2 text-xs text-text-secondary">
                            <span>{formatDate(result.resource.uploadedAt)}</span>
                            <span className="uppercase">{result.resource.fileType}</span>
                          </div>
                        </div>

                        <div className="flex-shrink-0">
                          <Link href={`/resources/${result.resource.id}`}>
                            <Button variant="outline" size="sm">
                              Ouvrir
                              <ArrowRight className="h-4 w-4 ml-2" />
                            </Button>
                          </Link>
                        </div>
                      </div>
                    </CardContent>
                  </Card>
                ))}
              </>
            )}
          </div>
        )}
      </div>
    </DashboardLayout>
  );
}
