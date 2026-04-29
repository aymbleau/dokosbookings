<script setup lang="ts">
import BGuideContentPanel from "@/components/BGuideContentPanel.vue";
import BGuideOutlinePanel from "@/components/BGuideOutlinePanel.vue";
import type { Stage } from "@/components/BGuideOutlinePanel.vue";
import BGuideSupplyDrawer from "@/components/BGuideSupplyDrawer.vue";
import BGuideHistoryModal from "@/components/BGuideHistoryModal.vue";
import BGuideSuggestionsModal from "@/components/BGuideSuggestionsModal.vue";
import type { Supply } from "@/components/BGuideSupplyRow.vue";
import type { Step, Attachment } from "@/components/BGuideStepCard.vue";
import BOpenInDeskButton from "@/components/edit/BOpenInDeskButton.vue";
import { errorMessage } from "@/utils";
import { getSessionUserInfo } from "@/composables/session";
import { BLayout } from "@/dokos-ui";
import { createResource, Dialog as FDialog } from "frappe-ui";
import { computed, ref, watch } from "vue";
import { useRouter } from "vue-router";
import { useTitle } from "@vueuse/core";

const props = defineProps<{ slug?: string }>();
const router = useRouter();
const userInfo = getSessionUserInfo();

// ---------- Guide state ----------
const guide = ref<{
	name: string;
	slug: string;
	title: string;
	status: "Draft" | "Published" | "Archived";
	cover_image: string;
	summary: string;
	difficulty: string;
	estimated_duration: number;
	display_mode: string;
	open_to_community: boolean;
	author: string;
	co_editors: { user: string; full_name?: string }[];
	resources: { resource: string; notes?: string }[];
	stages: Stage[];
	supplies: Supply[];
	tags: string[];
	can_write: boolean;
} | null>(null);

const selectedId = ref<string | null>(null);
const isDirty = ref(false);
const saving = ref(false);
const saveLabel = ref<"save" | "saving" | "saved">("save");
const suppliesDrawerOpen = ref(false);
const historyModalOpen = ref(false);
const suggestionsModalOpen = ref(false);
const uploadingCover = ref(false);

useTitle(computed(() => guide.value?.title ? `${__("Edit")} — ${guide.value.title}` : __("New guide")));

// ---------- Load guide ----------
const loadResource = createResource({
	url: "bookings.ui.api.get_guide_for_edit",
	auto: false,
	onSuccess(data: any) {
		guide.value = data;
		isDirty.value = false;
	},
	onError(err: any) {
		
		
		if (err?.exc_type === "PermissionError" || err?.exc_type === "frappe.exceptions.PermissionError") {
			router.replace({ name: "CreationGuides" });
		} else {
			router.replace({ name: "CreationGuides" });
		}
		
	},
});

function loadGuide(): void {
	loadResource.fetch(props.slug ? { slug: props.slug } : {});
}
loadGuide();
watch(() => props.slug, loadGuide);

// ---------- Save ----------
const saveResource = createResource({
	url: "bookings.ui.api.save_guide",
	auto: false,
	onSuccess(data: any) {
		saving.value = false;
		isDirty.value = false;
		saveLabel.value = "saved";
		setTimeout(() => (saveLabel.value = "save"), 2000);
		if (!guide.value!.name && data.slug) {
			router.replace({ name: "EditCreationGuide", params: { slug: data.slug } });
		}
		if (guide.value) {
			guide.value.name = data.name;
			guide.value.slug = data.slug;
		}
	},
	onError(err: any) {
		saving.value = false;
		saveLabel.value = "save";
		let msg = __("Failed to save guide");
		if (err?.messages?.length) {
			msg = err.messages[0];
			msg = msg.replace(/<[^>]*>?/gm, '');
		} else if (err?.message) {
			msg = err.message;
		}
		errorMessage(__("Error"), msg);
	},
});

function save(): void {
	if (!guide.value) return;
	saving.value = true;
	saveLabel.value = "saving";
	saveResource.fetch({ guide_data: JSON.stringify(guide.value) }).catch((err: any) => {
		console.error("Save guide failed:", err);
	});
}

// Autosave
let autosaveTimer: ReturnType<typeof setTimeout> | null = null;
watch(
	isDirty,
	(dirty) => {
		if (!dirty) return;
		if (autosaveTimer) clearTimeout(autosaveTimer);
		autosaveTimer = setTimeout(save, 1500);
	},
);

function markDirty(): void {
	isDirty.value = true;
}

// ---------- Guide field updates ----------
function updateGuideField(field: string, value: unknown): void {
	if (!guide.value) return;
	(guide.value as any)[field] = value;
	markDirty();
}

// ---------- Cover image upload ----------
async function uploadCoverImage(event: Event): Promise<void> {
	const file = (event.target as HTMLInputElement).files?.[0];
	if (!file || !guide.value) return;
	uploadingCover.value = true;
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
			updateGuideField("cover_image", data.message.file_url);
		}
	} finally {
		uploadingCover.value = false;
		(event.target as HTMLInputElement).value = "";
	}
}

// ---------- Stage / step helpers ----------
function generateId(): string {
	return Math.random().toString(36).slice(2, 12);
}

function addStage(): void {
	if (!guide.value) return;
	const newStage: Stage = {
		name: generateId(),
		title: `${__("Stage")} ${guide.value.stages.length + 1}`,
		steps: [],
	};
	guide.value.stages.push(newStage);
	selectedId.value = newStage.name;
	markDirty();
}

function removeStage(si: number): void {
	if (!guide.value) return;
	guide.value.stages.splice(si, 1);
	selectedId.value = null;
	markDirty();
}

function moveStage(si: number, dir: -1 | 1): void {
	if (!guide.value) return;
	const arr = guide.value.stages;
	const target = si + dir;
	if (target < 0 || target >= arr.length) return;
	[arr[si], arr[target]] = [arr[target], arr[si]];
	markDirty();
}

function addStep(stageIdx: number): void {
	if (!guide.value) return;
	const newStep: Step = {
		name: generateId(),
		idx: guide.value.stages[stageIdx].steps.length + 1,
		title: `${__("Step")} ${guide.value.stages[stageIdx].steps.length + 1}`,
		supplies: [],
		attachments: [],
	};
	guide.value.stages[stageIdx].steps.push(newStep);
	selectedId.value = newStep.name;
	markDirty();
}

function removeStep(stageIdx: number, stepIdx: number): void {
	if (!guide.value) return;
	guide.value.stages[stageIdx].steps.splice(stepIdx, 1);
	selectedId.value = null;
	markDirty();
}

function moveStep(stageIdx: number, stepIdx: number, dir: -1 | 1): void {
	if (!guide.value) return;
	const arr = guide.value.stages[stageIdx].steps;
	const target = stepIdx + dir;
	if (target < 0 || target >= arr.length) return;
	[arr[stepIdx], arr[target]] = [arr[target], arr[stepIdx]];
	markDirty();
}

function updateStage(stageIdx: number, field: string, value: unknown): void {
	if (!guide.value) return;
	(guide.value.stages[stageIdx] as any)[field] = value;
	markDirty();
}

function updateStep(stageIdx: number, stepIdx: number, field: string, value: unknown): void {
	if (!guide.value) return;
	(guide.value.stages[stageIdx].steps[stepIdx] as any)[field] = value;
	markDirty();
}

function addSupplyToStep(stageIdx: number, stepIdx: number): void {
	if (!guide.value) return;
	const step = guide.value.stages[stageIdx].steps[stepIdx];
	if (!step.supplies) step.supplies = [];
	step.supplies.push({ name: generateId(), item_name: "", supply_type: "Material" });
	markDirty();
}

function removeSupplyFromStep(stageIdx: number, stepIdx: number, supplyIdx: number): void {
	if (!guide.value) return;
	guide.value.stages[stageIdx].steps[stepIdx].supplies?.splice(supplyIdx, 1);
	markDirty();
}

function updateSupplyInStep(stageIdx: number, stepIdx: number, supplyIdx: number, value: Supply): void {
	if (!guide.value || !guide.value.stages[stageIdx].steps[stepIdx].supplies) return;
	guide.value.stages[stageIdx].steps[stepIdx].supplies![supplyIdx] = value;
	markDirty();
}

function addAttachmentToStep(stageIdx: number, stepIdx: number, attachment: Attachment): void {
	if (!guide.value) return;
	const step = guide.value.stages[stageIdx].steps[stepIdx];
	if (!step.attachments) step.attachments = [];
	step.attachments.push(attachment);
	markDirty();
}

function removeAttachmentFromStep(stageIdx: number, stepIdx: number, attachmentIdx: number): void {
	if (!guide.value) return;
	guide.value.stages[stageIdx].steps[stepIdx].attachments?.splice(attachmentIdx, 1);
	markDirty();
}

// Guide-level supplies (from drawer)
function addGuideLevelSupply(): void {
	if (!guide.value) return;
	guide.value.supplies.push({ name: generateId(), item_name: "", supply_type: "Material" });
	markDirty();
}

function updateGuideLevelSupply(idx: number, value: Supply): void {
	if (!guide.value) return;
	guide.value.supplies[idx] = value;
	markDirty();
}

function removeGuideLevelSupply(idx: number): void {
	if (!guide.value) return;
	guide.value.supplies.splice(idx, 1);
	markDirty();
}

const allProjectSupplies = computed<Supply[]>(() => {
	if (!guide.value) return [];
	const supplies = [...(guide.value.supplies ?? [])];
	for (const stage of guide.value.stages) {
		for (const step of stage.steps) {
			if (step.supplies) {
				supplies.push(...step.supplies);
			}
		}
	}
	return supplies;
});

// ---------- Delete guide ----------
const showDeleteConfirm = ref(false);
const deleteGuideResource = createResource({
	url: "bookings.ui.api.delete_guide",
	auto: false,
	onSuccess() {
		router.replace({ name: "CreationGuides" });
	},
	onError(err: any) {
		let msg = __("Failed to delete guide");
		if (err?.messages?.length) {
			msg = err.messages[0];
			msg = msg.replace(/<[^>]*>?/gm, '');
		} else if (err?.message) {
			msg = err.message;
		}
		errorMessage(__("Error"), msg);
		showDeleteConfirm.value = false;
	},
});

function deleteGuide(): void {
	if (!guide.value?.name) return;
	deleteGuideResource.fetch({ guide_name: guide.value.name });
}
</script>

<template>
	<BLayout :full-page="true">
		<div v-if="guide" class="flex flex-col h-screen overflow-hidden">
			<!-- Topbar -->
			<div class="shrink-0 border-b border-gray-200 bg-white px-4 py-2 flex items-center gap-3 flex-wrap">
				<!-- cover image — click to upload -->
				<label class="relative w-10 h-10 rounded bg-gradient-to-br from-blue-100 to-gray-200 shrink-0 overflow-hidden cursor-pointer group">
					<img v-if="guide.cover_image" :src="guide.cover_image" class="w-full h-full object-cover" />
					<div v-else class="w-full h-full flex items-center justify-center text-gray-400">
						<LucideImage class="w-5 h-5" />
					</div>
					<div class="absolute inset-0 bg-black/40 opacity-0 group-hover:opacity-100 transition-opacity flex items-center justify-center">
						<LucideUpload v-if="!uploadingCover" class="w-4 h-4 text-white" />
						<div v-else class="w-4 h-4 animate-spin rounded-full border-2 border-white border-t-transparent" />
					</div>
					<input type="file" accept="image/*" class="hidden" @change="uploadCoverImage" />
				</label>

				<!-- title input (slug is generated server-side from name) -->
				<input
					type="text"
					:value="guide.title"
					:placeholder="__('Guide title')"
					class="text-lg font-semibold border-0 focus:outline-none flex-1 min-w-0"
					@input="updateGuideField('title', ($event.target as HTMLInputElement).value)"
				/>

				<!-- slug read-only display -->
				<span v-if="guide.slug" class="text-xs text-gray-400 font-mono hidden md:block">
					/{{ guide.slug }}
				</span>

				<!-- status -->
				<select
					:value="guide.status"
					class="text-sm border border-gray-200 rounded px-2 py-1 focus:outline-none focus:ring-1 focus:ring-blue-400"
					@change="updateGuideField('status', ($event.target as HTMLSelectElement).value)"
				>
					<option value="Draft">{{ __("Draft") }}</option>
					<option value="Published">{{ __("Published") }}</option>
					<option value="Archived">{{ __("Archived") }}</option>
				</select>

				<!-- difficulty -->
				<select
					:value="guide.difficulty"
					class="text-sm border border-gray-200 rounded px-2 py-1 focus:outline-none focus:ring-1 focus:ring-blue-400"
					@change="updateGuideField('difficulty', ($event.target as HTMLSelectElement).value)"
				>
					<option value="">{{ __("Difficulty") }}</option>
					<option value="Beginner">{{ __("Beginner") }}</option>
					<option value="Intermediate">{{ __("Intermediate") }}</option>
					<option value="Advanced">{{ __("Advanced") }}</option>
				</select>


				<div class="flex items-center gap-2 ml-auto">
					<!-- supplies toggle -->
					<button
						type="button"
						class="flex items-center gap-1.5 text-sm text-gray-500 hover:text-gray-700 border border-gray-200 rounded px-2 py-1"
						@click="suppliesDrawerOpen = !suppliesDrawerOpen"
					>
						<LucidePackage class="w-4 h-4" />
						{{ allProjectSupplies.length }}
					</button>

					<!-- preview -->
					<a
						v-if="guide.slug"
						:href="`/bookings-ui/creation-guides/${guide.slug}`"
						target="_blank"
						class="flex items-center gap-1.5 text-sm text-gray-500 hover:text-gray-700 border border-gray-200 rounded px-2 py-1"
					>
						<LucideEye class="w-4 h-4" />
						{{ __("Preview") }}
					</a>

					<!-- history -->
					<button
						v-if="guide.name"
						type="button"
						class="flex items-center gap-1.5 text-sm text-gray-500 hover:text-gray-700 border border-gray-200 rounded px-2 py-1"
						:title="__('Edit history')"
						@click="historyModalOpen = true"
					>
						<LucideHistory class="w-4 h-4" />
						{{ __("History") }}
					</button>
					<button
						type="button"
						:class="[
							'flex items-center gap-1.5 text-sm border rounded px-2 py-1 transition-colors',
							guide.pending_suggestions_count > 0 
								? 'text-blue-700 border-blue-300 bg-blue-50 hover:bg-blue-100 hover:border-blue-400 font-medium' 
								: 'text-gray-500 hover:text-gray-700 border-gray-200 hover:bg-gray-50'
						]"
						:title="__('Review Suggestions')"
						@click="suggestionsModalOpen = true"
					>
						<LucideListChecks class="w-4 h-4" />
						{{ __("Suggestions") }}
						<span v-if="guide.pending_suggestions_count > 0" class="ml-1 bg-blue-600 text-white text-[10px] leading-none px-1.5 py-0.5 rounded-full font-bold">
							{{ guide.pending_suggestions_count }}
						</span>
					</button>


					<!-- save -->
					<button
						type="button"
						:class="[
							'flex items-center gap-1.5 text-sm px-3 py-1 rounded transition-colors',
							isDirty ? 'bg-blue-600 text-white hover:bg-blue-700' : 'bg-gray-100 text-gray-500',
						]"
						:disabled="saving"
						@click="save"
					>
						<LucideSave v-if="saveLabel === 'save'" class="w-4 h-4" />
						<div v-else-if="saveLabel === 'saving'" class="w-4 h-4 animate-spin rounded-full border-2 border-white border-t-transparent" />
						<LucideCheck v-else class="w-4 h-4" />
						{{ saveLabel === "saving" ? __("Saving…") : saveLabel === "saved" ? __("Saved") : __("Save") }}
					</button>

					<!-- delete guide -->
					<button
						v-if="guide.name"
						type="button"
						class="flex items-center gap-1.5 text-sm border border-red-200 rounded px-2 py-1 text-red-500 hover:text-red-700 hover:bg-red-50 transition-colors"
						@click="showDeleteConfirm = true"
						:title="__('Delete guide')"
					>
						<LucideTrash class="w-4 h-4" />
						<span class="hidden md:inline">{{ __("Delete") }}</span>
					</button>

					<!-- exit edit mode -->
					<button
						type="button"
						class="flex items-center gap-1.5 text-sm border border-gray-200 rounded px-2 py-1 text-gray-500 hover:text-gray-700 hover:bg-gray-50 transition-colors"
						@click="router.push(guide.slug ? { name: 'CreationGuide', params: { slug: guide.slug } } : { name: 'CreationGuides' })"
						:title="__('Exit edit mode')"
					>
						<LucideX class="w-4 h-4" />
						<span class="hidden md:inline">{{ __("Exit") }}</span>
					</button>
				</div>
			</div>

			<!-- Main editor area -->
			<div class="flex flex-1 overflow-hidden">
				<!-- Outline panel -->
				<div class="w-64 shrink-0 border-r border-gray-200 bg-gray-50 overflow-y-auto p-2">
					<BGuideOutlinePanel
						:stages="guide.stages"
						:selected-id="selectedId"
						@select="(id) => (selectedId = id)"
						@add-stage="addStage"
						@add-step="addStep"
						@remove-stage="removeStage"
						@remove-step="removeStep"
						@move-stage="moveStage"
						@move-step="moveStep"
					/>
				</div>

				<!-- Content panel -->
				<BGuideContentPanel
					:selected-id="selectedId"
					:stages="guide.stages"
					:summary="guide.summary"
					:estimated-duration="guide.estimated_duration"
					:open-to-community="guide.open_to_community"
					:author="guide.author"
					:resources="guide.resources"
					:co-editors="guide.co_editors"
					@update-guide="updateGuideField"
					@update-stage="updateStage"
					@update-step="updateStep"
					@add-supply-to-step="addSupplyToStep"
					@remove-supply-from-step="removeSupplyFromStep"
					@update-supply-in-step="updateSupplyInStep"
					@add-attachment-to-step="addAttachmentToStep"
					@remove-attachment-from-step="removeAttachmentFromStep"
				/>
			</div>

			<!-- Supplies drawer -->
			<BGuideSupplyDrawer
				:supplies="allProjectSupplies"
				:open="suppliesDrawerOpen"
				@close="suppliesDrawerOpen = false"
				@add="addGuideLevelSupply"
				@update="updateGuideLevelSupply"
				@remove="removeGuideLevelSupply"
			/>

			<!-- History modal -->
			<BGuideHistoryModal
				:guide-name="guide.name"
				:open="historyModalOpen"
				@close="historyModalOpen = false"
			/>
			<BGuideSuggestionsModal
				:guide-name="guide.name"
				:open="suggestionsModalOpen"
				@close="suggestionsModalOpen = false"
				@refresh="loadGuide"
			/>

			<!-- Delete confirmation modal -->
			<FDialog
				v-model="showDeleteConfirm"
				:options="{ title: __('Delete this guide?') }"
			>
				<template #body-content>
					<p class="text-gray-600 mb-6">
						{{ __("Are you sure you want to delete this guide? This action cannot be undone.") }}
					</p>
					<div class="flex justify-end gap-3">
						<button
							type="button"
							class="px-4 py-2 text-sm font-medium text-gray-700 bg-white border border-gray-300 rounded-md shadow-sm hover:bg-gray-50 focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-blue-500"
							@click="showDeleteConfirm = false"
						>
							{{ __("Cancel") }}
						</button>
						<button
							type="button"
							class="px-4 py-2 text-sm font-medium text-white bg-red-600 border border-transparent rounded-md shadow-sm hover:bg-red-700 focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-red-500"
							:disabled="deleteGuideResource.loading"
							@click="deleteGuide"
						>
							<div v-if="deleteGuideResource.loading" class="w-4 h-4 mr-2 animate-spin rounded-full border-2 border-white border-t-transparent inline-block align-middle" />
							{{ __("Delete") }}
						</button>
					</div>
				</template>
			</FDialog>

		</div>

		<div v-else class="flex justify-center py-20">
			<div class="animate-spin rounded-full h-10 w-10 border-b-2 border-blue-600" />
		</div>
	</BLayout>
</template>
