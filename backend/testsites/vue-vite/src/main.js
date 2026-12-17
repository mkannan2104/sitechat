import {createApp,h} from 'vue'
import {createRouter,createWebHistory,RouterLink,RouterView} from 'vue-router'
const page=(title,body)=>({mounted(){document.title=title},render:()=>h('div',[h('h1',title.split(' – ')[0]),...body.map(b=>typeof b==='string'?h('p',b):b)])})
const L=(to,t)=>h('p',[h(RouterLink,{to},()=>t)])
const routes=[
 {path:'/',component:page('Quillmark Software – Docs platform',['Quillmark is a documentation platform for engineering teams, launched in 2021. It supports Markdown, versioned docs and full-text search.',L('/pricing','Pricing'),L('/docs/getting-started','Docs')])},
 {path:'/pricing',component:page('Pricing – Quillmark',['The Starter plan costs $9 per user per month. The Team plan costs $24 per user per month and adds SSO and audit logs. Enterprise pricing is custom.',L('/pricing/faq','Pricing FAQ')])},
 {path:'/pricing/faq',component:page('Pricing FAQ – Quillmark',['Annual billing gives a 20% discount. There is a 14-day free trial and no credit card is required.'])},
 {path:'/docs/getting-started',component:page('Getting started – Quillmark',['Install the CLI with npm install -g quillmark, then run quill init to create a project.',L('/docs/getting-started/deploy','Deploying')])},
 {path:'/docs/getting-started/deploy',component:page('Deploying – Quillmark',['Run quill publish to deploy. Sites are served from a global CDN with automatic HTTPS.'])},
]
createApp({render:()=>h('div',[h('nav',[h(RouterLink,{to:'/'},()=>'Home'),' ',h(RouterLink,{to:'/pricing'},()=>'Pricing')]),h(RouterView)])}).use(createRouter({history:createWebHistory(),routes})).mount('#app')
