"use client";
import useSWR, { type SWRConfiguration } from "swr";
import { fetcher } from "@/lib/api";

/** SWR over the BFF. Pass null to skip. Keeps previous data while params change (no flashing skeletons). */
export function useApi<T>(path: string | null, cfg?: SWRConfiguration<T>) {
  return useSWR<T>(path, fetcher as (p: string) => Promise<T>, { keepPreviousData: true, revalidateOnFocus: true, shouldRetryOnError: false, ...cfg });
}
