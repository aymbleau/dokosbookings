<script setup lang="ts">
import BGuideSupplyRow from "@/components/BGuideSupplyRow.vue";
import type { Supply } from "@/components/BGuideSupplyRow.vue";
import type { Stage } from "@/components/BGuideOutlinePanel.vue";
import type { Step } from "@/components/BGuideStepCard.vue";
import { BTextEditor } from "@/dokos-ui";
import { computed } from "vue";

const props = defineProps<{
	selectedId: string | null;
	stages: Stage[];
	// guide-level fields for metadata panel
	summary: string;
	estimatedDuration: number;
	openToCommunity: boolean;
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
}>();

// Resolve what's selected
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
					rows="3"
					class="w-full border border-gray-200 rounded-lg px-3 py-2 text-sm focus:outline-none focus:ring-1 focus:ring-blue-400 resize-none"
					@input="emit('update-guide', 'summary', ($event.target as HTMLTextAreaElement).value)"
				/>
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
					:content="currentStage.description ?? ''"
					@change="emit('update-stage', selectedStageIdx, 'description', $event)"
				/>
			</div>
		</div>

		<!-- Step editor -->
		<div v-else-if="currentStep && selectedStepInfo" class="space-y-4 max-w-2xl">
			<div>
				<label class="block text-xs font-medium text-gray-500 mb-1">{{ __("Step title") }}</label>
				<input
					type="text"
					:value="currentStep.title"
					class="w-full text-lg font-semibold border-0 border-b border-gray-200 pb-1 focus:outline-none focus:border-blue-400"
					@input="emit('update-step', selectedStepInfo.stageIdx, selectedStepInfo.stepIdx, 'title', ($event.target as HTMLInputElement).value)"
				/>
			</div>
			<div>
				<label class="block text-xs font-medium text-gray-500 mb-1">{{ __("Instructions") }}</label>
				<BTextEditor
					:content="currentStep.instructions ?? ''"
					@change="emit('update-step', selectedStepInfo.stageIdx, selectedStepInfo.stepIdx, 'instructions', $event)"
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

			<!-- Supplies for step -->
			<div>
				<label class="block text-xs font-medium text-gray-500 mb-1">{{ __("Supplies for this step") }}</label>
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
					class="mt-2 flex items-center gap-1.5 text-xs text-blue-600 hover:underline"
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
