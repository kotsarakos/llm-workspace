<!-- Seconds since this appeared, so that a slow local model does not look stuck. -->
<script lang="ts">
	import { onMount } from 'svelte';

	const started = Date.now();
	let seconds = 0;

	onMount(() => {
		const timer = setInterval(() => (seconds = Math.floor((Date.now() - started) / 1000)), 1000);
		return () => clearInterval(timer);
	});
</script>

{#if seconds >= 2}<span class="tabular-nums opacity-70" aria-hidden="true">{' '}{seconds}s</span
	>{/if}
