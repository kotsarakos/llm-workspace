// llm-workspace frontend settings.

/** Read-only now-playing endpoint of the Spotify MCP server (mcp-servers/spotify). */
export const SPOTIFY_NOW_PLAYING_URL = 'http://localhost:8765/now-playing';

/**
 * Buttons of chat cards that act without asking first, as "<server id>:<tool>".
 * Only harmless calls of our own MCP servers belong here.
 */
export const APP_TOOLS_WITHOUT_CONFIRMATION: ReadonlySet<string> = new Set(['focus:stop_focus']);
