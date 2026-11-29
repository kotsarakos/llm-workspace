<!-- Shows whether a model runs on this computer or in the cloud. -->
<script lang="ts">
	import { getContext } from 'svelte';
	import Tooltip from '$lib/components/common/Tooltip.svelte';
	import Cloud from '$lib/components/icons/Cloud.svelte';
	import Computer from '$lib/components/icons/Computer.svelte';
	import { modelLocation } from './models';
	import { pick } from './text';

	const i18n: any = getContext('i18n');

	// One model, or all the models a message goes to: one cloud model is enough to leave the computer.
	export let models: any[] = [];

	$: places = models.map(modelLocation);
	$: location = places.includes('cloud')
		? 'cloud'
		: places.length > 0 && places.every((place) => place === 'local')
			? 'local'
			: null;
	$: label =
		location === 'cloud'
			? pick({ en: 'Cloud', el: 'Cloud' }, $i18n.language)
			: pick({ en: 'Local', el: 'Τοπικό' }, $i18n.language);
	$: hint =
		location === 'cloud'
			? pick(
					{
						en: 'The chat and the results of tools are sent to this provider.',
						el: 'Η συνομιλία και τα αποτελέσματα των εργαλείων στέλνονται σε αυτόν τον πάροχο.'
					},
					$i18n.language
				)
			: pick(
					{
						en: 'This model runs locally.',
						el: 'Το μοντέλο τρέχει τοπικά.'
					},
					$i18n.language
				);
</script>

{#if location}
	<Tooltip content={hint} placement="top">
		<span
			data-model-location={location}
			class="flex shrink-0 items-center gap-1 rounded-full px-1.5 py-0.5 text-[0.625rem] leading-none font-medium {location ===
			'cloud'
				? 'bg-sky-500/15 text-sky-700 dark:text-sky-300'
				: 'bg-emerald-500/15 text-emerald-700 dark:text-emerald-300'}"
		>
			{#if location === 'cloud'}
				<Cloud className="size-2.5" strokeWidth="2" />
			{:else}
				<Computer className="size-2.5" strokeWidth="2" />
			{/if}
			{label}
		</span>
	</Tooltip>
{/if}
