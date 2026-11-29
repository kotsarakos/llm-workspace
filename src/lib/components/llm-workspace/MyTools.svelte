<!-- Every connected MCP server: whether it is running, what it can do and what to ask. -->
<script lang="ts">
	import { getContext, onMount } from 'svelte';
	import { goto } from '$app/navigation';
	import { getTools, getToolSpecs } from '$lib/apis/tools';
	import { showSidebar, mobile, tools, WEBUI_NAME } from '$lib/stores';
	import { getPageContext } from '$lib/utils/page';
	import Tooltip from '$lib/components/common/Tooltip.svelte';
	import PageTitle from '$lib/components/common/PageTitle.svelte';
	import Spinner from '$lib/components/common/Spinner.svelte';
	import Refresh from '$lib/components/icons/Refresh.svelte';
	import SidebarIcon from '$lib/components/icons/Sidebar.svelte';
	import { mcpServerId, serverExamples, serverIcon } from './tools';
	import { pick, type LocalText } from './text';

	const i18n: any = getContext('i18n');
	const { tab: pageTab } = getPageContext();

	type Spec = { name: string; description?: string };
	type State = { status: 'checking' | 'running' | 'stopped' | 'auth'; specs: Spec[] };

	let states: Record<string, State> = {};
	let failed = false;
	let alive = true;

	$: title = pick({ en: 'My tools', el: 'Τα εργαλεία μου' }, $i18n.language);
	$: say = (text: LocalText) => pick(text, $i18n.language);
	$: servers = (($tools ?? []) as { id: string; name: string; meta?: { description?: string } }[])
		.map((tool) => ({ ...tool, server: mcpServerId(tool.id) ?? '' }))
		.filter((tool) => tool.server);
	$: running = servers.filter(({ id }) => states[id]?.status === 'running').length;
	$: checking = servers.some(({ id }) => (states[id]?.status ?? 'checking') === 'checking');

	const STATUS: Record<State['status'], { text: LocalText; dot: string }> = {
		checking: { text: { en: 'Checking', el: 'Έλεγχος' }, dot: 'bg-base-400' },
		running: { text: { en: 'Running', el: 'Τρέχει' }, dot: 'bg-emerald-500' },
		stopped: { text: { en: 'Not running', el: 'Δεν τρέχει' }, dot: 'bg-red-500' },
		auth: { text: { en: 'Sign-in needed', el: 'Χρειάζεται σύνδεση' }, dot: 'bg-amber-500' }
	};

	const check = async (id: string) => {
		states = { ...states, [id]: { status: 'checking', specs: states[id]?.specs ?? [] } };
		let next: State;
		try {
			next = { status: 'running', specs: await getToolSpecs(localStorage.token, id) };
		} catch (error) {
			const auth = (error as { status?: number })?.status === 401;
			next = { status: auth ? 'auth' : 'stopped', specs: [] };
		}
		if (alive) states = { ...states, [id]: next };
	};

	const refresh = async () => {
		failed = false;
		try {
			tools.set(await getTools(localStorage.token));
		} catch {
			failed = true;
			return;
		}
		await Promise.all(servers.map(({ id }) => check(id)));
	};

	// Opens a new chat with the tool on and the text written, for the user to send.
	const tryExample = (id: string, prompt: string) =>
		goto('/?' + new URLSearchParams({ tools: id, q: prompt }));

	onMount(() => {
		void refresh();
		return () => (alive = false);
	});
</script>

<PageTitle title={title + ' / ' + $WEBUI_NAME} />

<div
	class="h-full max-h-full w-full max-w-full overflow-y-auto {$showSidebar && !pageTab
		? 'md:max-w-[calc(100%-var(--sidebar-width))]'
		: ''}"
>
	<div class="mx-auto max-w-5xl px-4 py-6 md:px-8">
		<div class="mb-6 flex items-start gap-3">
			{#if $mobile && !pageTab && !$showSidebar}
				<button
					type="button"
					class="rounded-lg p-1.5 hover:bg-base-100 dark:hover:bg-base-850"
					aria-label={$i18n.t('Open Sidebar')}
					on:click={() => showSidebar.set(true)}
				>
					<SidebarIcon className="size-4" />
				</button>
			{/if}
			<div class="flex-1">
				<h1 class="text-xl font-medium text-base-900 dark:text-base-50">
					{title}
				</h1>
				<p class="mt-0.5 text-sm text-base-500 dark:text-base-400" role="status">
					{#if failed}
						{say({ en: 'Could not load the tools.', el: 'Δεν φορτώθηκαν τα εργαλεία.' })}
					{:else if checking && servers.length}
						{say({ en: 'Checking the servers…', el: 'Έλεγχος των servers…' })}
					{:else}
						{say({
							en: `${running} of ${servers.length} servers running`,
							el: `Τρέχουν ${running} από ${servers.length} servers`
						})}
					{/if}
				</p>
			</div>
			<Tooltip content={say({ en: 'Check again', el: 'Νέος έλεγχος' })}>
				<button
					type="button"
					class="rounded-lg p-2 text-base-600 transition hover:bg-base-100 disabled:opacity-40 dark:text-base-300 dark:hover:bg-base-850"
					aria-label={say({ en: 'Check again', el: 'Νέος έλεγχος' })}
					disabled={checking && servers.length > 0}
					on:click={refresh}
				>
					<Refresh className="size-4" />
				</button>
			</Tooltip>
		</div>

		{#if !servers.length && $tools !== null && !failed}
			<p class="text-sm text-base-500">
				{say({
					en: 'No MCP server is connected. Add one in Admin Panel → Settings → Integrations.',
					el: 'Δεν υπάρχει συνδεδεμένος MCP server. Πρόσθεσε έναν από Admin Panel → Settings → Integrations.'
				})}
			</p>
		{/if}

		<ul class="grid gap-4 sm:grid-cols-2">
			{#each servers as server (server.id)}
				{@const state = states[server.id] ?? { status: 'checking', specs: [] }}
				{@const examples = serverExamples(server.server, $i18n.language)}
				<li
					data-server={server.server}
					data-status={state.status}
					class="flex flex-col rounded-2xl border border-violet-500/15 bg-base-0/70 p-4 backdrop-blur-sm dark:bg-base-850/50"
				>
					<div class="flex items-center gap-2.5">
						<span class="text-xl leading-none" aria-hidden="true">{serverIcon(server.server)}</span>
						<h2 class="min-w-0 flex-1 truncate font-medium text-base-900 dark:text-base-50">
							{server.name}
						</h2>
						<span class="flex items-center gap-1.5 text-xs text-base-600 dark:text-base-400">
							{#if state.status === 'checking'}
								<Spinner className="size-3" />
							{:else}
								<span class="size-2 rounded-full {STATUS[state.status].dot}" aria-hidden="true"
								></span>
							{/if}
							{say(STATUS[state.status].text)}
						</span>
					</div>
					{#if server.meta?.description}
						<p class="mt-1.5 text-sm text-base-500 dark:text-base-400">{server.meta.description}</p>
					{/if}

					{#if state.status === 'stopped'}
						<p class="mt-2 text-xs text-base-500 dark:text-base-400">
							{say({ en: 'Start it with', el: 'Ξεκίνησέ τον με' })}
							<code class="rounded bg-base-100 px-1 py-0.5 dark:bg-base-800">./start.sh</code>
						</p>
					{/if}

					{#if state.specs.length}
						<details class="mt-2 text-xs text-base-600 dark:text-base-400">
							<summary class="cursor-pointer select-none">
								{say({
									en: state.specs.length === 1 ? '1 tool' : `${state.specs.length} tools`,
									el: state.specs.length === 1 ? '1 εργαλείο' : `${state.specs.length} εργαλεία`
								})}
							</summary>
							<ul class="mt-1.5 space-y-1.5">
								{#each state.specs as spec (spec.name)}
									<li>
										<code class="text-violet-700 dark:text-violet-300">{spec.name}</code>
										{#if spec.description}
											<span class="line-clamp-2">{spec.description}</span>
										{/if}
									</li>
								{/each}
							</ul>
						</details>
					{/if}

					{#if examples.length}
						<div class="mt-auto flex flex-wrap gap-1.5 pt-3">
							{#each examples as example (example)}
								<button
									type="button"
									class="rounded-full border border-violet-500/20 bg-violet-500/5 px-2.5 py-1 text-left text-xs text-base-700 transition-colors hover:border-violet-500/45 hover:bg-violet-500/10 disabled:opacity-40 dark:text-base-300"
									disabled={state.status !== 'running'}
									on:click={() => tryExample(server.id, example)}
								>
									{example}
								</button>
							{/each}
						</div>
					{/if}
				</li>
			{/each}
		</ul>
	</div>
</div>
