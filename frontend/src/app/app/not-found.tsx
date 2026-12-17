import Link from "next/link";
export default function NotFound() {
  return <div className="py-24 text-center"><h1 className="text-2xl font-semibold">We couldn&apos;t find that page</h1><p className="mt-2 text-sm text-muted">It may have been moved or deleted.</p>
    <Link href="/app" className="mt-6 inline-block text-sm font-medium text-brand-600">Back to dashboard</Link></div>;
}
