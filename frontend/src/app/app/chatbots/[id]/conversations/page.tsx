"use client";
import { useBot } from "@/components/app/bot-context";
import { ConversationsView } from "@/components/app/conversations-view";

export default function BotConversations() {
  const { bot } = useBot();
  return <ConversationsView botId={bot.id} />;
}
