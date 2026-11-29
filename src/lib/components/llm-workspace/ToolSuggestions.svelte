<!-- One example for each of our connected MCP servers, on the new chat page. -->
<script lang="ts">
	import { getContext } from 'svelte';
	import { tools } from '$lib/stores';
	import { mcpServerId, serverExamples, serverIcon } from './tools';
	import { pick } from './text';

	const i18n: any = getContext('i18n');

	export let onSelect: (toolId: string, prompt: string) => void;

	const MAX = 4;
	// Phones have less room: the rest only shows from the sm breakpoint up.
	const MAX_PHONE = 3;

	$: suggestions = (($tools ?? []) as { id: string }[])
		.map((tool) => ({ id: tool.id, server: mcpServerId(tool.id) ?? '' }))
		.map((tool) => ({ ...tool, prompt: serverExamples(tool.server, $i18n.language)[0] }))
		.filter((tool) => tool.prompt)
		.slice(0, MAX);
</script>

{#if suggestions.length}
	<div class="mb-3">
		<h3
			id="tool-suggestions-heading"
			class="mb-1.5 px-1 text-left text-xs text-base-400 dark:text-base-500"
		>
			{pick({ en: 'Try a tool', el: 'Δοκίμασε ένα εργαλείο' }, $i18n.language)}
		</h3>
		<ul class="flex flex-wrap gap-1.5" aria-labelledby="tool-suggestions-heading">
			{#each suggestions as suggestion, index (suggestion.id)}
				<li class={index < MAX_PHONE ? '' : 'hidden sm:block'}>
					<button
						type="button"
						class="flex items-center gap-1.5 rounded-full border border-violet-500/20 bg-violet-500/5 px-3 py-1.5 text-[0.8125rem] text-base-700 transition-colors hover:border-violet-500/45 hover:bg-violet-500/10 dark:text-base-300 dark:hover:text-base-100"
						on:click={() => onSelect(suggestion.id, suggestion.prompt)}
					>
						<span aria-hidden="true">{serverIcon(suggestion.server)}</span>
						{suggestion.prompt}
					</button>
				</li>
			{/each}
		</ul>
	</div>
{/if}
