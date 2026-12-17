import Link from 'next/link'
export const dynamic='force-dynamic'
export default function Home(){return <main><h1>Juniper Ridge Outfitters</h1><p>Juniper Ridge Outfitters runs guided backpacking and rafting trips in Idaho since 2004. All guides are Wilderness First Responder certified.</p><Link href="/about">About</Link> <Link href="/contact">Contact</Link></main>}
