import { SearchResult, MatchType } from "@/lib/types";
import { getResourceById, getResources } from "./resource-service";

export async function searchResources(query: string): Promise<SearchResult[]> {
  if (!query.trim()) return [];

  const resources = await getResources({ search: query, status: "published" });
  const results: SearchResult[] = [];

  resources.forEach((resource) => {
    results.push({
      resource,
      snippet: resource.description || resource.title,
      matchType: "keyword",
    });
  });

  return results;
}
