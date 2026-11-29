// Texts of llm-workspace's own screens. They live here instead of the 60+ locale files of Open WebUI,
// so that updating from upstream stays easy. English is used for every language but Greek.

export type LocalText = { en: string; el: string };

export const pick = (text: LocalText, language: string | undefined): string =>
	language?.startsWith('el') ? text.el : text.en;
