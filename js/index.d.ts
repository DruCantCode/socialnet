export type Platform = "instagram" | "facebook" | "youtube" | "tiktok" | "twitter" | "threads"
  | "linkedin" | "reddit" | "x" | "ig" | "fb" | "yt";

export interface Item {
  platform: string;
  type: "post" | "video" | "comment" | "profile";
  id: string | null;
  url: string | null;
  author: string | null;
  author_name: string | null;
  title: string | null;
  text: string | null;
  created_at: string | null;
  likes: number | null;
  comments: number | null;
  shares: number | null;
  views: number | null;
  followers: number | null;
  media: string[];
  tags: string[];
  source: "ytdlp" | "oembed" | "html";
  raw?: Record<string, unknown>;
}

export interface Options {
  delay?: number;
  /** Cookie login per platform, atau path ke file cookies.txt. */
  cookies?: string | Partial<Record<"youtube" | "tiktok" | "instagram" | "facebook", string>>;
  envFile?: string;
  raw?: boolean;
}
export interface ListOptions extends Options { limit?: number }

export function get(url: string, options?: Options): Promise<Item>;
export function profile(platform: Platform, account: string, options?: Options): Promise<Item>;
export function posts(platform: Platform, account: string, options?: ListOptions): Promise<Item[]>;
export function search(platform: Platform, query: string, options?: ListOptions): Promise<Item[]>;
export function comments(url: string, options?: ListOptions): Promise<Item[]>;
export function parse(file: string, options?: { raw?: boolean }): Promise<Item>;
