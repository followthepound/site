// The page list, menus and shared helpers for every page.
// Each page's own content is in src/fragments/<slug>.html; src/lib/pages.json lists the pages,
// their titles, menu group and scripts. Every new page must be assigned to one of the four menus.
import { createHash } from 'node:crypto';
import { readFileSync } from 'node:fs';
import config from './pages.json';

export const SITE = 'Follow the Pound';
export const TAGLINE = 'Independent public finance transparency for England, Scotland, Wales and Northern Ireland';
export const DESCRIPTION = 'Follow where UK taxpayers’ money goes and who receives it, from official published data.';

export interface Page {
  slug: string;
  nav: string;
  title: string;
  lead?: string;
  group: string | null;
  scripts: string[];
}

export const PAGES: Page[] = config.pages as Page[];
export const MENUS: string[] = config.menus;
export const COMMON_SCRIPTS: string[] = config.common_scripts;

// Builds run from the repository root (npm run build).
const ROOT = process.cwd() + '/';

const fragments = import.meta.glob('../fragments/*.html', { query: '?raw', import: 'default', eager: true }) as Record<string, string>;

export function fragment(slug: string): string {
  const body = fragments[`../fragments/${slug}.html`];
  if (body === undefined) throw new Error(`Missing src/fragments/${slug}.html`);
  return body;
}

export function href(slug: string): string {
  return slug === 'index' ? './' : `./${slug}.html`;
}

// Which page holds each element id. Ids must be unique across the site so that old single-page
// links (index.html#procurement/...) and search results can be sent to the right page.
function buildIds(): Record<string, string> {
  const ids: Record<string, string> = {};
  for (const page of PAGES) {
    if (page.slug !== 'index' && !MENUS.includes(page.group ?? '')) {
      throw new Error(`${page.slug}: not in any top menu (set its group in src/lib/pages.json)`);
    }
    for (const m of fragment(page.slug).matchAll(/\sid="([^"]+)"/g)) {
      const id = m[1];
      if (ids[id] && ids[id] !== page.slug) throw new Error(`id "${id}" is used on both ${ids[id]} and ${page.slug}`);
      ids[id] = page.slug;
    }
  }
  return ids;
}
export const IDS = buildIds();

// A page's content, with links to a section on another page pointed at that page.
export function pageBody(slug: string): string {
  return fragment(slug).replace(/href="#([\w-]+)([^"]*)"/g, (all, id, rest) =>
    (IDS[id] ?? slug) === slug ? all : `href="${href(IDS[id])}#${id}${rest}"`).trim();
}

// The sections of a page, for its "On this page" list.
export function sections(slug: string): { id: string; title: string }[] {
  return [...fragment(slug).matchAll(/<section class="card" id="([^"]+)"><h2>(.*?)<\/h2>/g)].map((m) => ({ id: m[1], title: m[2] }));
}

// A script or stylesheet URL with a content hash, so browsers fetch a changed file straight away.
const hashes: Record<string, string> = {};
export function asset(name: string): string {
  const folder = name.endsWith('.css') ? 'css' : 'js';
  if (name === 'page-map.js') return `./assets/js/page-map.js?v=${createHash('sha1').update(JSON.stringify(IDS)).digest('hex').slice(0, 10)}`;
  hashes[name] ??= createHash('sha1').update(readFileSync(`${ROOT}assets/${folder}/${name}`)).digest('hex').slice(0, 10);
  return `./assets/${folder}/${name}?v=${hashes[name]}`;
}
