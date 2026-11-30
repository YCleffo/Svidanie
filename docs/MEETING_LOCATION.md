# Meeting location

The recipient's optional free-text place stays in `response.answers.place`. The optional `response.location` JSON object contains latitude, longitude, address and source (`manual` or `geoapify`). Existing records need no migration. The owner sees map links for the chosen coordinates, not the informal label. Place suggestions are advisory; food/activity rules are unchanged.

## Provider configuration

The map is loaded only after explicit interaction. Leaflet displays OpenStreetMap raster tiles when no key is set, subject to the OSM tile usage policy and best-effort availability. Configure a suitable commercial tile/geocoding provider before production traffic grows. Set `GEOAPIFY_PUBLIC_KEY` in the deployment environment for Geoapify tiles, address autocomplete and reverse geocoding; restrict this public browser key to approved origins and enforce provider usage quotas. Never put a private/server-only key here. Recreate the frontend container after changing it. The key is intentionally public Nuxt runtime configuration.

Address search is explicitly enabled by the recipient, debounced, cancelable, and limited to five results. Only the entered query or requested point is sent to Geoapify. Map requests use an origin-only referrer and do not expose private invitation URLs. Keep Geoapify and OpenStreetMap attribution visible. Update the production privacy disclosure and review provider terms before enabling real geocoding. Do not implement autocomplete on the public Nominatim instance.

Free text and manual coordinates remain usable when the provider is not configured, returns no matches, or is unavailable. Browser geolocation is requested only through the explicit current-location button and requires user permission and a secure context (HTTPS or localhost). The selected coordinates remain a draft until confirmed; map tiles may load around that position. The same-origin permissions policy permits geolocation on UI pages so client-side navigation works. API responses still deny it. In local tests, intercept map/geocoding requests; never send synthetic keys to external APIs.

See https://operations.osmfoundation.org/policies/tiles/ and https://www.geoapify.com/terms-and-conditions/.


## Automatic reverse lookup

Selecting a point triggers a debounced reverse lookup. The user is notified that the point coordinates are sent to the address provider. Only a confirmed point and resolved address are saved. Existing custom text is preserved; a previously auto-filled address is replaced on point change. If lookup fails, coordinates remain usable. Geoapify is preferred if configured. For local development without a key, the Nitro proxy uses the public Photon demo endpoint, limited to one concurrent request and at least 1100 ms between upstream requests, with a bounded 15-minute in-memory cache. It sends only coordinates rounded to five decimals, not invitation URLs, names or cookies. The selected coordinates themselves retain six decimals. The source "manual" identifies a manually selected point even when Photon resolves its address; OSM attribution is shown on the final answer.

The public Photon demo is best-effort, not a production dependency. Set PHOTON_REVERSE_URL to a dedicated Photon reverse endpoint for a public site, or "disabled" to disable fallback. With SITE_ORIGIN configured and no dedicated endpoint, fallback is disabled. Update the privacy disclosure before public deployment. Use one frontend instance for the demo limiter. See https://github.com/komoot/photon.