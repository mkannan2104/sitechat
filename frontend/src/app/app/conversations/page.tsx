import type { Metadata } from "next";
import { ConversationsView } from "@/components/app/conversations-view";
import { PageHeader } from "@/components/app/shell";

export const metadata: Metadata = { title: "Conversations" };

export default function ConversationsPage() {
  return (<><PageHeader title="Conversations" description="Every chat visitors had with your chatbots, with full transcripts." /><ConversationsView /></>);
}
