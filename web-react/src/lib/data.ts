import type { LabBundle } from "./types";

const base = import.meta.env.BASE_URL;

export async function loadLab(): Promise<LabBundle> {
  const response = await fetch(`${base}data/lab.json`);
  if (!response.ok) {
    throw new Error(`Could not load lab dataset (${response.status})`);
  }
  return (await response.json()) as LabBundle;
}

export async function loadGeojson(): Promise<{
  type: string;
  features: Array<{
    type: string;
    properties: { geoid: string; name: string; namelsad: string };
    geometry: unknown;
  }>;
}> {
  const response = await fetch(`${base}data/ma_municipalities.geojson`);
  if (!response.ok) {
    throw new Error(`Could not load municipal GeoJSON (${response.status})`);
  }
  return await response.json();
}

export function dataUrl(path: string): string {
  return `${base}data/${path}`;
}
