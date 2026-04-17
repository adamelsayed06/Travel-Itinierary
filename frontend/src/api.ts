import axios from "axios";

const BASE = import.meta.env.VITE_API_URL ?? "http://localhost:8000";

const http = axios.create({ baseURL: BASE });

export async function submitCollection(url: string): Promise<{ id: number; status: string; platform: string }> {
  const { data } = await http.post("/api/collections", { url });
  return data;
}

export async function getStatus(id: number): Promise<{ id: number; status: string; error: string | null; video_count: number }> {
  const { data } = await http.get(`/api/collections/${id}/status`);
  return data;
}

export async function getItinerary(id: number): Promise<Itinerary> {
  const { data } = await http.get(`/api/collections/${id}/itinerary`);
  return data;
}

// ---- Types ----

export interface ItinerarySlot {
  time: "morning" | "afternoon" | "evening";
  place: string;
  type: "activity" | "food" | "stay" | "neighborhood";
  why: string;
}

export interface ItineraryDay {
  day: number;
  theme: string;
  slots: ItinerarySlot[];
}

export interface CategoryItem {
  name: string;
  why: string;
}

export interface Itinerary {
  destination: string;
  days: ItineraryDay[];
  categories: {
    restaurants: CategoryItem[];
    activities: CategoryItem[];
    neighborhoods: CategoryItem[];
    stays: CategoryItem[];
  };
}
