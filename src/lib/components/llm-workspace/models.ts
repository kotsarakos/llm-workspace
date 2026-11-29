type ModelLike = {
	id?: string;
	owned_by?: string;
	connection_type?: string | null;
	ollama?: { remote_host?: string } | null;
	info?: { base_model_id?: string | null } | null;
};

/**
 * Where a model runs, as set in its connection. Ollama also lists models that it forwards to its cloud.
 * null when it is not known, for example for agents: better no badge than a wrong one.
 */
export const modelLocation = (model: ModelLike | undefined | null): 'local' | 'cloud' | null => {
	if (model?.connection_type === 'external') return 'cloud';
	if (model?.connection_type !== 'local') return null;
	const ids = [model.id, model.info?.base_model_id];
	const forwarded = !!model.ollama?.remote_host || ids.some((id) => /[:-]cloud$/.test(id ?? ''));
	return forwarded ? 'cloud' : 'local';
};
