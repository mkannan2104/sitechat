import Link from 'next/link'
export const metadata={title:'Juniper Ridge Outfitters',description:'Outdoor gear and guided trips'}
export default function Root({children}){return <html lang="en"><body><nav><Link href="/">Home</Link> <Link href="/services">Trips</Link> <Link href="/menu/camp-kitchen">Camp kitchen</Link></nav>{children}<footer>Juniper Ridge Outfitters, Boise ID</footer></body></html>}
