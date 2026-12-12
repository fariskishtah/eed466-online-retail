/** Browser-side URL for JSON assets (configurable via NEXT_PUBLIC_DATA_BASE_URL, default <basePath>/data). */
export const dataUrl = (name: string): string => {
  const base = process.env.NEXT_PUBLIC_DATA_BASE_URL ?? `${process.env.NEXT_PUBLIC_BASE_PATH ?? ""}/data`;
  const v = process.env.NEXT_PUBLIC_DATA_VERSION;
  return `${base.replace(/\/$/, "")}/${name}${v ? `?v=${v}` : ""}`;
};
export const assetUrl = (rel: string): string => `${process.env.NEXT_PUBLIC_BASE_PATH ?? ""}/${rel.replace(/^\//, "")}`;
