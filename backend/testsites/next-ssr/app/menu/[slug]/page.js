export const dynamic='force-dynamic'
export async function generateMetadata({params}){const {slug}=await params;return {title:`Menu: ${slug} – Juniper Ridge Outfitters`}}
export default async function M({params}){const {slug}=await params;return <main><h1>Menu: {slug}</h1><p>Every trip includes three meals a day cooked on-site. Vegetarian and vegan options are available with 14 days notice. The signature dinner is dutch-oven peach cobbler.</p></main>}
