<script setup lang="ts">
import BGuideSupplyRow from "@/components/BGuideSupplyRow.vue";
import type { Supply } from "@/components/BGuideSupplyRow.vue";
import type { Stage } from "@/components/BGuideOutlinePanel.vue";
import type { Step, Attachment } from "@/components/BGuideStepCard.vue";
import { BTextEditor } from "@/dokos-ui";
import { computed, ref } from "vue";
import { createResource, Autocomplete as FAutocomplete } from "frappe-ui";

const props = defineProps<{
	selectedId: string | null;
	stages: Stage[];
	summary: string;
	estimatedDuration: number;
	openToCommunity: boolean;
	author: string;
	resources: { resource: string; notes?: string }[];
	coEditors: { user: string }[];
}>();

const emit = defineEmits<{
	(e: "update-guide", field: string, value: unknown): void;
	(e: "update-stage", stageIdx: number, field: string, value: unknown): void;
	(e: "update-step", stageIdx: number, stepIdx: number, field: string, value: unknown): void;
	(e: "add-supply-to-step", stageIdx: number, stepIdx: number): void;
	(e: "remove-supply-from-step", stageIdx: number, stepIdx: number, supplyIdx: number): void;
	(e: "update-supply-in-step", stageIdx: number, stepIdx: number, supplyIdx: number, value: Supply): void;
	(e: "add-attachment-to-step", stageIdx: number, stepIdx: number, attachment: Attachment): void;
	(e: "remove-attachment-from-step", stageIdx: number, stepIdx: number, attachmentIdx: number): void;
}>();

const selectedStageIdx = computed(() => {
	if (!props.selectedId || props.selectedId === "__guide__") return -1;
	return props.stages.findIndex((s) => s.name === props.selectedId);
});

const selectedStepInfo = computed<{ stageIdx: number; stepIdx: number } | null>(() => {
	if (!props.selectedId || props.selectedId === "__guide__") return null;
	for (let si = 0; si < props.stages.length; si++) {
		const sti = props.stages[si].steps.findIndex((s) => s.name === props.selectedId);
		if (sti !== -1) return { stageIdx: si, stepIdx: sti };
	}
	return null;
});

const currentStage = computed<Stage | null>(() =>
	selectedStageIdx.value >= 0 ? props.stages[selectedStageIdx.value] : null,
);

const currentStep = computed<Step | null>(() => {
	const info = selectedStepInfo.value;
	return info ? props.stages[info.stageIdx].steps[info.stepIdx] : null;
});

const uploading = ref<Record<string, boolean>>({});

const resourcesList = createResource({
	url: "frappe.client.get_list",
	params: {
		doctype: "Booking Resource",
		fields: ["name", "label", "route"],
		limit_page_length: 0,
	},
	cache: "booking_resources_list_pure",
	auto: true,
	transform(data: any[]) {
		return data.map((r) => ({
			value: r.name,
			label: r.label || r.name,
		}));
	},
});

const userList = createResource({
	url: "frappe.client.get_list",
	params: {
		doctype: "User",
		fields: ["name", "full_name"],
		filters: { user_type: "System User", enabled: 1 },
		limit_page_length: 0,
	},
	cache: "user_list_pure",
	auto: true,
	transform(data: any[]) {
		const existingUsers = new Set(props.coEditors.map(e => e.user).filter(Boolean));
		if (props.author) existingUsers.add(props.author);

		return data
			.filter((u) => !existingUsers.has(u.name))
			.map((u) => ({
				value: u.name,
				label: u.full_name || u.name,
			}));
	},
});

async function uploadImage(
	event: Event,
	stageIdx: number,
	stepIdx: number,
	imageType: "Before" | "After",
): Promise<void> {
	const file = (event.target as HTMLInputElement).files?.[0];
	if (!file) return;
	const key = `${stageIdx}-${stepIdx}-${imageType}`;
	uploading.value[key] = true;
	try {
		const formData = new FormData();
		formData.append("file", file, file.name);
		formData.append("is_private", "0");
		const response = await fetch("/api/method/upload_file", {
			method: "POST",
			body: formData,
			headers: { "X-Frappe-CSRF-Token": (window as any).csrf_token || "" },
		});
		const data = await response.json();
		if (data.message?.file_url) {
			emit("add-attachment-to-step", stageIdx, stepIdx, {
				name: Math.random().toString(36).slice(2, 12),
				file_url: data.message.file_url,
				file_name: file.name,
				image_type: imageType,
			});
		}
	} finally {
		uploading.value[key] = false;
		(event.target as HTMLInputElement).value = "";
	}
}

function beforeImages(step: Step) {
	return (step.attachments ?? []).filter(
		(a) => /\.(jpe?g|png|webp|gif)$/i.test(a.file_url ?? "") && (a.image_type ?? "After") === "Before",
	);
}

function afterImages(step: Step) {
	return (step.attachments ?? []).filter(
		(a) => /\.(jpe?g|png|webp|gif)$/i.test(a.file_url ?? "") && (a.image_type ?? "After") === "After",
	);
}

function removeAttachment(stageIdx: number, stepIdx: number, attachment: Attachment): void {
	const step = props.stages[stageIdx].steps[stepIdx];
	const idx = (step.attachments ?? []).findIndex((a) => a.name === attachment.name);
	if (idx !== -1) emit("remove-attachment-from-step", stageIdx, stepIdx, idx);
}
</script>

<template>
	<div class="flex-1 overflow-y-auto p-6">
		<!-- Guide metadata -->
		<div v-if="!selectedId || selectedId === '__guide__'" class="space-y-5 max-w-2xl">
			<h2 class="font-semibold text-gray-700">{{ __("Guide information") }}</h2>
			<div>
				<label class="block text-xs font-medium text-gray-500 mb-1">{{ __("Summary") }}</label>
				<textarea
					:value="summary"
					:placeholder="__('Describe your guide in a few sentences…')"
					rows="20"
					class="w-full border border-gray-200 rounded-lg px-3 py-2 text-sm focus:outline-none focus:ring-1 focus:ring-blue-400 resize-none"
					@input="emit('update-guide', 'summary', ($event.target as HTMLTextAreaElement).value)"
				/>
			</div>

			<!-- Linked Resources -->
			<div>
				<label class="block text-xs font-medium text-gray-500 mb-2">{{ __("Linked Booking Resources") }}</label>
				<div class="space-y-2 mb-2">
					<div v-for="(res, idx) in resources" :key="idx" class="flex items-center gap-2">
						<FAutocomplete
							:modelValue="res.resource"
							:options="resourcesList.data"
							:placeholder="__('Search resource…')"
							class="w-1/2"
							@update:modelValue="(val: any) => {
								const updated = [...resources];
								updated[idx].resource = val?.value || val;
								emit('update-guide', 'resources', updated);
							}"
						/>
						<input
							type="text"
							:value="res.notes ?? ''"
							:placeholder="__('Notes (optional)')"
							class="flex-1 border border-gray-200 rounded px-3 py-1.5 text-sm focus:outline-none focus:ring-1 focus:ring-blue-400 h-8"
							@input="($event: Event) => {
								const updated = [...resources];
								updated[idx].notes = ($event.target as HTMLInputElement).value;
								emit('update-guide', 'resources', updated);
							}"
						/>
						<button
							type="button"
							class="text-gray-400 hover:text-red-500"
							@click="() => {
								const updated = [...resources];
								updated.splice(idx, 1);
								emit('update-guide', 'resources', updated);
							}"
						>
							<LucideX class="w-4 h-4" />
						</button>
					</div>
				</div>
				<button
					type="button"
					class="text-xs text-blue-600 hover:underline flex items-center gap-1"
					@click="() => {
						const updated = [...(resources || []), { resource: '', notes: '' }];
						emit('update-guide', 'resources', updated);
					}"
				>
					<LucidePlus class="w-3 h-3" />
					{{ __("Add resource link") }}
				</button>
			</div>

			<!-- Co-editors -->
			<div>
				<label class="block text-xs font-medium text-gray-500 mb-2">{{ __("Co-editors") }}</label>
				<div class="space-y-2 mb-2">
					<div v-for="(editor, idx) in coEditors" :key="idx" class="flex items-center gap-2">
						<FAutocomplete
							:modelValue="editor.user"
							:options="userList.data"
							:placeholder="__('Search user…')"
							class="w-1/2"
							@update:modelValue="(val: any) => {
								const updated = [...coEditors];
								updated[idx].user = val?.value || val;
								emit('update-guide', 'co_editors', updated);
							}"
						/>
						<button
							type="button"
							class="text-gray-400 hover:text-red-500"
							@click="() => {
								const updated = [...coEditors];
								updated.splice(idx, 1);
								emit('update-guide', 'co_editors', updated);
							}"
						>
							<LucideX class="w-4 h-4" />
						</button>
					</div>
				</div>
				<button
					type="button"
					class="text-xs text-blue-600 hover:underline flex items-center gap-1"
					@click="() => {
						const updated = [...(coEditors || []), { user: '' }];
						emit('update-guide', 'co_editors', updated);
					}"
				>
					<LucidePlus class="w-3 h-3" />
					{{ __("Add co-editor") }}
				</button>
			</div>

			<div class="flex items-center gap-3">
				<label class="flex items-center gap-2 cursor-pointer text-sm text-gray-600">
					<input
						type="checkbox"
						:checked="openToCommunity"
						class="rounded"
						@change="emit('update-guide', 'open_to_community', ($event.target as HTMLInputElement).checked)"
					/>
					{{ __("Open to community edits") }}
				</label>
			</div>
		</div>

		<!-- Stage editor -->
		<div v-else-if="currentStage" class="space-y-4 max-w-2xl">
			<div>
				<label class="block text-xs font-medium text-gray-500 mb-1">{{ __("Stage title") }}</label>
				<input
					type="text"
					:value="currentStage.title"
					class="w-full text-lg font-semibold border-0 border-b border-gray-200 pb-1 focus:outline-none focus:border-blue-400"
					@input="emit('update-stage', selectedStageIdx, 'title', ($event.target as HTMLInputElement).value)"
				/>
			</div>
			<div>
				<label class="block text-xs font-medium text-gray-500 mb-1">{{ __("Description") }}</label>
				<BTextEditor
					:key="`stage-desc-${currentStage.name}`"
					:modelValue="currentStage.description ?? ''"
					@update:modelValue="emit('update-stage', selectedStageIdx, 'description', $event)"
				/>
			</div>
		</div>

		<!-- Step editor -->
		<div v-else-if="currentStep && selectedStepInfo" class="max-w-5xl flex gap-6">
			<!-- Main content area -->
			<div class="flex-1 space-y-5">
				<div>
					<label class="block text-xs font-medium text-gray-500 mb-1">{{ __("Step title") }}</label>
					<input
						type="text"
						:value="currentStep.title"
						class="w-full text-lg font-semibold border-0 border-b border-gray-200 pb-1 focus:outline-none focus:border-blue-400"
						@input="emit('update-step', selectedStepInfo.stageIdx, selectedStepInfo.stepIdx, 'title', ($event.target as HTMLInputElement).value)"
					/>
				</div>

				<!-- Images area (Before & After side-by-side) -->
				<div class="grid grid-cols-2 gap-4">
					<!-- Before images -->
					<div>
						<label class="block text-xs font-medium text-gray-500 mb-2">
							{{ __("Before image (optional)") }}
						</label>
						<div class="grid grid-cols-1 gap-2 mb-2">
							<div
								v-for="img in beforeImages(currentStep)"
								:key="img.name"
								class="relative aspect-video rounded-lg overflow-hidden border border-gray-200 group"
							>
								<img :src="img.file_url" :alt="img.file_name ?? ''" class="w-full h-full object-cover" />
								<button
									type="button"
									class="absolute top-1 right-1 bg-black/60 text-white rounded p-0.5 opacity-0 group-hover:opacity-100 transition-opacity"
									@click="removeAttachment(selectedStepInfo.stageIdx, selectedStepInfo.stepIdx, img)"
								>
									<LucideX class="w-3 h-3" />
								</button>
							</div>
						</div>
						<label
							class="flex items-center gap-2 text-xs text-blue-600 hover:underline cursor-pointer"
							:class="{ 'opacity-50 pointer-events-none': uploading[`${selectedStepInfo.stageIdx}-${selectedStepInfo.stepIdx}-Before`] }"
						>
							<LucideImagePlus class="w-3.5 h-3.5" />
							{{ uploading[`${selectedStepInfo.stageIdx}-${selectedStepInfo.stepIdx}-Before`] ? __("Uploading…") : __("Add before image") }}
							<input
								type="file"
								accept="image/*"
								class="hidden"
								@change="uploadImage($event, selectedStepInfo.stageIdx, selectedStepInfo.stepIdx, 'Before')"
							/>
						</label>
					</div>

					<!-- After images -->
					<div>
						<label class="block text-xs font-medium text-gray-500 mb-2">
							{{ __("After image (optional)") }}
						</label>
						<div class="grid grid-cols-1 gap-2 mb-2">
							<div
								v-for="img in afterImages(currentStep)"
								:key="img.name"
								class="relative aspect-video rounded-lg overflow-hidden border border-gray-200 group"
							>
								<img :src="img.file_url" :alt="img.file_name ?? ''" class="w-full h-full object-cover" />
								<button
									type="button"
									class="absolute top-1 right-1 bg-black/60 text-white rounded p-0.5 opacity-0 group-hover:opacity-100 transition-opacity"
									@click="removeAttachment(selectedStepInfo.stageIdx, selectedStepInfo.stepIdx, img)"
								>
									<LucideX class="w-3 h-3" />
								</button>
							</div>
						</div>
						<label
							class="flex items-center gap-2 text-xs text-blue-600 hover:underline cursor-pointer"
							:class="{ 'opacity-50 pointer-events-none': uploading[`${selectedStepInfo.stageIdx}-${selectedStepInfo.stepIdx}-After`] }"
						>
							<LucideImagePlus class="w-3.5 h-3.5" />
							{{ uploading[`${selectedStepInfo.stageIdx}-${selectedStepInfo.stepIdx}-After`] ? __("Uploading…") : __("Add after image") }}
							<input
								type="file"
								accept="image/*"
								class="hidden"
								@change="uploadImage($event, selectedStepInfo.stageIdx, selectedStepInfo.stepIdx, 'After')"
							/>
						</label>
					</div>
				</div>

				<div>
					<label class="block text-xs font-medium text-gray-500 mb-1">{{ __("Instructions") }}</label>
					<BTextEditor
						:key="`step-inst-${currentStep.name}`"
						:modelValue="currentStep.instructions ?? ''"
						@update:modelValue="emit('update-step', selectedStepInfo.stageIdx, selectedStepInfo.stepIdx, 'instructions', $event)"
					/>
				</div>

				<div>
					<label class="block text-xs font-medium text-gray-500 mb-1">{{ __("Tip / Warning (optional)") }}</label>
					<input
						type="text"
						:value="currentStep.tip ?? ''"
						:placeholder="__('Add a tip or warning…')"
						class="w-full border border-gray-200 rounded px-3 py-1.5 text-sm focus:outline-none focus:ring-1 focus:ring-blue-400"
						@input="emit('update-step', selectedStepInfo.stageIdx, selectedStepInfo.stepIdx, 'tip', ($event.target as HTMLInputElement).value)"
					/>
				</div>
			</div>

			<!-- Supplies panel -->
			<div class="w-80 shrink-0 border-l border-gray-100 pl-6">
				<label class="block text-xs font-medium text-gray-500 mb-2">{{ __("Supplies for this step") }}</label>
				<div class="space-y-1">
					<BGuideSupplyRow
						v-for="(supply, supplyIdx) in currentStep.supplies"
						:key="supply.name ?? supplyIdx"
						:supply="supply"
						@update="emit('update-supply-in-step', selectedStepInfo.stageIdx, selectedStepInfo.stepIdx, supplyIdx, $event)"
						@remove="emit('remove-supply-from-step', selectedStepInfo.stageIdx, selectedStepInfo.stepIdx, supplyIdx)"
					/>
				</div>
				<button
					type="button"
					class="mt-3 flex items-center gap-1.5 text-xs text-blue-600 hover:underline"
					@click="emit('add-supply-to-step', selectedStepInfo.stageIdx, selectedStepInfo.stepIdx)"
				>
					<LucidePlus class="w-3 h-3" />
					{{ __("Add supply") }}
				</button>
			</div>
		</div>

		<div v-else class="text-sm text-gray-400 text-center py-12">
			{{ __("Select a stage or step to edit, or add a new stage.") }}
		</div>
	</div>
</template>
