<script setup lang="ts">
import { Dialog as FDialog, createResource } from "frappe-ui";
import { ref, watch, computed } from "vue";

const props = defineProps<{
	guideName: string | null;
	open: boolean;
}>();

const emit = defineEmits<{
	(e: "close"): void;
	(e: "refresh"): void;
}>();

interface Suggestion {
	name: string;
	user: string;
	creation: string;
	suggested_changes: string;
	data?: any;
}

const suggestions = ref<Suggestion[]>([]);
const handlingSuggestion = ref<string | null>(null);

const suggestionsByUsers = computed(() => {
	const groups: Record<string, Suggestion[]> = {};
	for (const sug of suggestions.value) {
		if (!groups[sug.user]) {
			groups[sug.user] = [];
		}
		groups[sug.user].push(sug);
	}
	return groups;
});

const listResource = createResource({
	url: "bookings.ui.api.get_guide_suggestions",
	auto: false,
	onSuccess(data: Suggestion[]) {
		suggestions.value = data;
	},
});

const approveResource = createResource({
	url: "bookings.ui.api.approve_guide_suggestion",
	auto: false,
	onSuccess() {
		emit("refresh");
		handlingSuggestion.value = null;
		if (props.guideName) listResource.fetch({ guide_name: props.guideName });
	},
	onError() {
		handlingSuggestion.value = null;
	}
});

const rejectResource = createResource({
	url: "bookings.ui.api.reject_guide_suggestion",
	auto: false,
	onSuccess() {
		emit("refresh");
		handlingSuggestion.value = null;
		if (props.guideName) listResource.fetch({ guide_name: props.guideName });
	},
	onError() {
		handlingSuggestion.value = null;
	}
});

watch(
	() => props.open,
	(isOpen) => {
		if (isOpen && props.guideName) {
			listResource.fetch({ guide_name: props.guideName });
		}
	}
);

function approve(name: string) {
	handlingSuggestion.value = name;
	approveResource.submit({ suggestion_name: name });
}

function reject(name: string) {
	handlingSuggestion.value = name;
	rejectResource.submit({ suggestion_name: name });
}

function formatDate(dateStr: string): string {
	const d = new Date(dateStr);
	return d.toLocaleString();
}

function stripHtml(html: any): string {
	if (!html) return "";
	let text = String(html);
	text = text.replace(/<br\s*\/?>/gi, '\n');
	text = text.replace(/<\/p>|<\/div>|<\/li>/gi, '\n');
	text = text.replace(/<[^>]*>?/gm, '');
	text = text.replace(/&nbsp;/g, ' ');
	text = text.replace(/&/g, '&');
	text = text.replace(/</g, '<');
	text = text.replace(/>/g, '>');
	return text.replace(/\n\s*\n/g, '\n').trim();
}

function formatRowData(tableName: string, data: any): string {
	if (!data) return "";
	if (tableName.toLowerCase().includes("resource")) {
		return data.resource || data.name || "";
	}
	if (tableName.toLowerCase().includes("supplies") || tableName.toLowerCase().includes("supply")) {
		return `${data.item_name || ""} (${data.supply_type || ""})`.trim();
	}
	if (tableName.toLowerCase().includes("stages") || tableName.toLowerCase().includes("stage")) {
		return `Stage: ${data.title || data.name || ""}`;
	}
	if (tableName.toLowerCase().includes("steps") || tableName.toLowerCase().includes("step")) {
		return `Step: ${data.title || data.name || ""}`;
	}
	if (tableName.toLowerCase().includes("editor")) {
		return `Co-editor: ${data.user || ""}`;
	}
	return JSON.stringify(data, null, 2);
}
</script>

<template>
	<FDialog
		:modelValue="open"
		@update:modelValue="(val) => { if (!val) emit('close'); }"
		:options="{ title: __('Pending Edit Suggestions'), size: 'md' }"
	>
		<template #body-content>
			<div class="px-4 py-4 max-h-[60vh] overflow-y-auto">
				<div v-if="listResource.loading" class="flex justify-center py-8">
					<div class="w-6 h-6 border-2 border-blue-600 border-t-transparent rounded-full animate-spin"></div>
				</div>
				<div v-else-if="suggestions.length === 0" class="text-center text-gray-500 py-8">
					{{ __("No pending suggestions.") }}
				</div>
				<div v-else class="space-y-6">
					<div v-for="(userSuggestions, user) in suggestionsByUsers" :key="user" class="border rounded p-4">
						<h3 class="text-lg font-semibold mb-4 border-b pb-2">{{ user }}</h3>
						<div class="space-y-4">
							<div v-for="sug in userSuggestions" :key="sug.name" class="border rounded p-4 bg-gray-50">
								<div class="flex justify-between items-start mb-2">
									<div>
										<div class="text-xs text-gray-500">{{ formatDate(sug.creation) }}</div>
									</div>
									<div class="flex gap-2">
										<button
											@click="approve(sug.name)"
											class="px-2 py-1 bg-green-100 text-green-700 rounded text-xs hover:bg-green-200 font-medium disabled:opacity-50"
											:disabled="handlingSuggestion === sug.name"
										>
											{{ handlingSuggestion === sug.name && approveResource.loading ? __('Approving...') : __("Approve") }}
										</button>
										<button
											@click="reject(sug.name)"
											class="px-2 py-1 bg-red-100 text-red-700 rounded text-xs hover:bg-red-200 font-medium disabled:opacity-50"
											:disabled="handlingSuggestion === sug.name"
										>
											{{ handlingSuggestion === sug.name && rejectResource.loading ? __('Rejecting...') : __("Reject") }}
										</button>
									</div>
								</div>

								<div v-if="sug.data" class="mt-2 text-xs text-gray-600">
									<div v-if="sug.data.changed && sug.data.changed.length > 0">
										<details v-for="(c, idx) in sug.data.changed" :key="'c' + idx" class="mt-1 group">
											<summary class="cursor-pointer list-none flex items-center gap-1.5 text-gray-600 hover:text-gray-900">
												<svg class="w-3 h-3 transition-transform group-open:rotate-90" fill="none" viewBox="0 0 24 24" stroke="currentColor">
													<path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M9 5l7 7-7 7" />
												</svg>
												<span>{{ __("Changed") }} <span class="font-medium">{{ c[0] }}</span></span>
											</summary>
											<div class="mt-1.5 ml-4 grid grid-cols-2 gap-2 text-[11px] overflow-x-auto">
												<div v-if="c[1]" class="bg-red-50 text-red-700 px-2 py-2 rounded whitespace-pre-wrap"><div class="font-bold mb-1 select-none border-b border-red-200 pb-1">{{ __("Old") }}</div>{{ stripHtml(c[1]) }}</div>
												<div v-else class="bg-gray-50 rounded"></div>
												<div v-if="c[2]" class="bg-green-50 text-green-700 px-2 py-2 rounded whitespace-pre-wrap"><div class="font-bold mb-1 select-none border-b border-green-200 pb-1">{{ __("New") }}</div>{{ stripHtml(c[2]) }}</div>
												<div v-else class="bg-gray-50 rounded"></div>
											</div>
										</details>
									</div>
									<div v-if="sug.data.row_changed && sug.data.row_changed.length > 0">
										<details v-for="(r, idx) in sug.data.row_changed" :key="'rc' + idx" class="mt-1 group">
											<summary class="cursor-pointer list-none flex items-center gap-1.5 text-gray-600 hover:text-gray-900">
												<svg class="w-3 h-3 transition-transform group-open:rotate-90" fill="none" viewBox="0 0 24 24" stroke="currentColor">
													<path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M9 5l7 7-7 7" />
												</svg>
												<span>{{ __("Row Changed in") }} <span class="font-medium">{{ r[0] }}</span></span>
											</summary>
											<div class="mt-1.5 ml-4 flex flex-col gap-4">
												<div v-for="(row_change, rcIdx) in r[3]" :key="'rcc' + rcIdx" class="flex flex-col gap-1 text-[11px] overflow-x-auto">
													<div class="font-medium text-gray-500 mb-1 border-b pb-1">{{ row_change[0] }}</div>
													<div class="grid grid-cols-2 gap-2">
														<div v-if="row_change[1]" class="bg-red-50 text-red-700 px-2 py-2 rounded whitespace-pre-wrap"><div class="font-bold mb-1 select-none border-b border-red-200 pb-1">{{ __("Old") }}</div>{{ stripHtml(row_change[1]) }}</div>
														<div v-else class="bg-gray-50 rounded"></div>
														<div v-if="row_change[2]" class="bg-green-50 text-green-700 px-2 py-2 rounded whitespace-pre-wrap"><div class="font-bold mb-1 select-none border-b border-green-200 pb-1">{{ __("New") }}</div>{{ stripHtml(row_change[2]) }}</div>
														<div v-else class="bg-gray-50 rounded"></div>
													</div>
												</div>
											</div>
										</details>
									</div>
									<div v-if="sug.data.added && sug.data.added.length > 0">
										<details v-for="(a, idx) in sug.data.added" :key="'a' + idx" class="mt-1 group">
											<summary class="cursor-pointer list-none flex items-center gap-1.5 text-gray-600 hover:text-gray-900 ml-4">
												<svg class="w-3 h-3 transition-transform group-open:rotate-90" fill="none" viewBox="0 0 24 24" stroke="currentColor">
													<path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M9 5l7 7-7 7" />
												</svg>
												<span class="w-1.5 h-1.5 rounded-full bg-green-500 shrink-0"></span>
												<span>{{ __("Added to") }} <span class="font-medium">{{ a[0] }}</span></span>
											</summary>
											<div class="mt-1.5 ml-8 bg-green-50 text-green-800 px-3 py-2 rounded text-[11px] overflow-x-auto whitespace-pre-wrap font-mono">
												{{ formatRowData(a[0], a[1]) }}
											</div>
										</details>
									</div>
									<div v-if="sug.data.removed && sug.data.removed.length > 0">
										<details v-for="(r, idx) in sug.data.removed" :key="'r' + idx" class="mt-1 group">
											<summary class="cursor-pointer list-none flex items-center gap-1.5 text-gray-600 hover:text-gray-900 ml-4">
												<svg class="w-3 h-3 transition-transform group-open:rotate-90" fill="none" viewBox="0 0 24 24" stroke="currentColor">
													<path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M9 5l7 7-7 7" />
												</svg>
												<span class="w-1.5 h-1.5 rounded-full bg-red-500 shrink-0"></span>
												<span>{{ __("Removed from") }} <span class="font-medium">{{ r[0] }}</span></span>
											</summary>
											<div class="mt-1.5 ml-8 bg-red-50 text-red-800 px-3 py-2 rounded text-[11px] overflow-x-auto whitespace-pre-wrap font-mono">
												{{ formatRowData(r[0], r[1]) }}
											</div>
										</details>
									</div>
								</div>

							</div>
						</div>
					</div>
				</div>
			</div>
		</template>
		<template #actions>
			<div class="w-full flex justify-end">
				<button type="button" class="px-4 py-2 bg-gray-100 text-gray-700 rounded hover:bg-gray-200 text-sm font-medium" @click="emit('close')">
					{{ __("Close") }}
				</button>
			</div>
		</template>
	</FDialog>
</template>
