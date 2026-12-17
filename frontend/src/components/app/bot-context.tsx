"use client";
import { createContext, useContext } from "react";
import type { ChatbotDetail } from "@/lib/types";

type Ctx = { bot: ChatbotDetail; refresh: () => Promise<unknown>; running: boolean };
export const BotCtx = createContext<Ctx | null>(null);
export const useBot = () => useContext(BotCtx)!;
