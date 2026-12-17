"use client";
import { Button } from "@/components/ui/button";
export default function AppError({ reset }: { error: Error; reset: () => void }) {
  return <div className="py-24 text-center"><h1 className="text-xl font-semibold">Something went wrong</h1><p className="mt-2 text-sm text-muted">Please try again. If it keeps happening, refresh the page.</p>
    <Button className="mt-6" variant="outline" onClick={reset}>Try again</Button></div>;
}
