<script setup lang="ts">
import { Dialog as FDialog } from "frappe-ui";
import { createResource } from "frappe-ui";
import { ref, watch } from "vue";

const props = defineProps<{
	guideName: string | null;
	open: boolean;
}>();

const emit = defineEmits<{
	(e: "close"): void;
}>();

interface HistoryEntry {
	name: string;
	user: string;
	user_full_name: string;
	creation: string;
	is_creation?: boolean;
	data?: any;
}

const history = ref<HistoryEntry[]>([]);

const historyResource = createResource({
	url: "bookings.ui.api_handlers.creation_guide.get_guide_history",
	auto: false,
	onSuccess(data: HistoryEntry[]) {
		history.value = data;
	},
});

watch(
	() => props.open,
	(isOpen) => {
		if (isOpen && props.guideName) {
			history.value = [];
			historyResource.fetch({ guide_name: props.guideName });
		}
	}
);

function formatDate(dateStr: string): string {
	const d = new Date(dateStr);
	return d.toLocaleString(undefined, {
		year: "numeric",
		month: "short",
		day: "numeric",
		hour: "2-digit",
		minute: "2-digit",
	});
}

function stripHtml(html: any): string {
	if (!html) return "";
	let text = String(html);
	text = text.replace(/<br\s*\/?>/gi, '\n');
	text = text.replace(/<\/p>|<\/div>|<\/li>/gi, '\n');
	text = text.replace(/<[^>]*>?/gm, '');
	text = text.replace(/&nbsp;/g, ' ');
	text = text.replace(/&amp;/g, '&');
	text = text.replace(/&lt;/g, '<');
	text = text.replace(/&gt;/g, '>');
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
		:options="{
			title: __('Edit History'),
			size: 'md',
		}"
	>
		<template #body-content>
			<div class="px-4 py-4 max-h-[60vh] overflow-y-auto">
				<div v-if="historyResource.loading" class="flex justify-center py-8">
					<div class="w-6 h-6 border-2 border-blue-600 border-t-transparent rounded-full animate-spin"></div>
				</div>
				<div v-else-if="history.length === 0" class="text-center text-gray-500 py-8">
					{{ __("No history found.") }}
				</div>
				<div v-else class="space-y-4">
					<div v-for="(entry, index) in history" :key="entry.name" class="flex gap-4">
						<div class="flex flex-col items-center">
							<div class="w-2.5 h-2.5 rounded-full bg-blue-600 shrink-0 mt-1.5"></div>
							<div v-if="index !== history.length - 1" class="w-px flex-1 bg-gray-200 mt-2 mb-1"></div>
						</div>
						<div class="flex-1 pb-4">
							<div class="text-sm font-medium text-gray-900">
								{{ entry.user_full_name }}
							</div>
							<div class="text-xs text-gray-500 mt-0.5">
								{{ formatDate(entry.creation) }}
								<span v-if="entry.is_creation" class="ml-2 bg-blue-50 text-blue-600 px-1.5 py-0.5 rounded text-[10px] uppercase font-semibold">
									{{ __("Created") }}
								</span>
								<span v-else class="ml-2 bg-gray-100 text-gray-600 px-1.5 py-0.5 rounded text-[10px] uppercase font-semibold">
									{{ __("Edited") }}
								</span>
							</div>
							<div v-if="entry.data" class="mt-2 text-xs text-gray-600">
								<div v-if="entry.data.changed && entry.data.changed.length > 0">
									<details v-for="(c, idx) in entry.data.changed" :key="'c' + idx" class="mt-1 group">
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
								<div v-if="entry.data.row_changed && entry.data.row_changed.length > 0">
									<details v-for="(r, idx) in entry.data.row_changed" :key="'rc' + idx" class="mt-1 group">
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
								<div v-if="entry.data.added && entry.data.added.length > 0">
									<details v-for="(a, idx) in entry.data.added" :key="'a' + idx" class="mt-1 group">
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
								<div v-if="entry.data.removed && entry.data.removed.length > 0">
									<details v-for="(r, idx) in entry.data.removed" :key="'r' + idx" class="mt-1 group">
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
		</template>
		<template #actions>
			<div class="w-full flex justify-end">
				<button
					type="button"
					class="px-4 py-2 bg-gray-100 text-gray-700 rounded hover:bg-gray-200 text-sm font-medium"
					@click="emit('close')"
				>
					{{ __("Close") }}
				</button>
			</div>
		</template>
	</FDialog>
</template>