// llm-workspace frontend settings.

/**
 * Buttons of chat cards that act without asking first, as "<server id>:<tool>".
 * Only harmless calls of our own MCP servers belong here.
 */
export const APP_TOOLS_WITHOUT_CONFIRMATION: ReadonlySet<string> = new Set(['focus:stop_focus']);
