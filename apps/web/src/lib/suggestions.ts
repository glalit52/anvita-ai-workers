"use client";
import { create } from "zustand";
import { get, isLive, post } from "./api";

export interface LiveSuggestion { id: string; title: string; evidence: string; prompt: string; examples: string[]; apps: string[]; templateId: string | null; occurrences: number }

/** Automations the API's proactive engine suggests (live mode). Shared by Home and the sidebar. */
export const useSuggestions = create<{ items: LiveSuggestion[] | null; load: () => Promise<void>; decide: (id: string, action: "accept" | "dismiss") => Promise<void> }>((set) => ({
  items: null,
  load: async () => {
    if (!isLive()) return;
    try {
      set({ items: (await get<{ data: LiveSuggestion[] }>("/suggestions")).data });
    } catch {
      set({ items: [] });
    }
  },
  decide: async (id, action) => {
    await post(`/suggestions/${id}/${action}`);
    set((s) => ({ items: (s.items ?? []).filter((x) => x.id !== id) }));
  },
}));
