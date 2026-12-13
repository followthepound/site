// Astro builds the HTML pages into dist/. The data (data/) and the page scripts (assets/) are not
// copied by Astro: pages.yml assembles them with dist/ into the published site.
import { defineConfig } from 'astro/config';

export default defineConfig({
  site: 'https://followthepound.uk',
  publicDir: 'src/public',
  outDir: 'dist',
  build: { format: 'file', assets: 'assets/astro' },
  trailingSlash: 'ignore',
  devToolbar: { enabled: false },
});
