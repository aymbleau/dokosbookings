<script setup lang="ts">
import type { Supply } from "@/components/BGuideSupplyRow.vue";
import type { Step } from "@/components/BGuideStepCard.vue";
import { ref } from "vue";

export interface Stage {
	name: string;
	title: string;
	description?: string;
	estimated_duration?: number;
	steps: Step[];
}

const props = defineProps<{
	stages: Stage[];
	selectedId: string | null;
}>();

const emit = defineEmits<{
	(e: "select", id: string, type: "guide" | "stage" | "step"): void;
	(e: "add-stage"): void;
	(e: "add-step", stageIdx: number): void;
	(e: "remove-stage", stageIdx: number): void;
	(e: "remove-step", stageIdx: number, stepIdx: number): void;
	(e: "move-stage", fromIdx: number, dir: -1 | 1): void;
	(e: "move-step", stageIdx: number, stepIdx: number, dir: -1 | 1): void;
}>();

const expandedStages = ref<Set<number>>(new Set([0]));

function toggleStage(i: number): void {
	if (expandedStages.value.has(i)) {
		expandedStages.value.delete(i);
	} else {
		expandedStages.value.add(i);
	}
}
</script>

<template>
	<div class="flex flex-col h-full overflow-y-auto text-sm">
		<!-- guide root -->
		<button
			type="button"
			:class="[
				'flex items-center gap-2 px-3 py-2 rounded text-left w-full hover:bg-gray-100 transition-colors',
				selectedId === '__guide__' ? 'bg-blue-50 text-blue-700' : 'text-gray-700',
			]"
			@click="emit('select', '__guide__', 'guide')"
		>
			<LucideFileText class="w-4 h-4 shrink-0" />
			<span class="font-medium truncate">{{ __("Guide info") }}</span>
		</button>

		<div class="mt-1 space-y-0.5">
			<div v-for="(stage, si) in stages" :key="stage.name">
				<!-- stage row -->
				<div class="flex items-center group/stage">
					<button
						type="button"
						class="flex items-center gap-1.5 flex-1 min-w-0 px-3 py-1.5 rounded-l hover:bg-gray-100"
						:class="selectedId === stage.name ? 'bg-blue-50 text-blue-700' : 'text-gray-800'"
						@click="emit('select', stage.name, 'stage')"
					>
						<button
							type="button"
							class="shrink-0 hover:text-gray-600"
							@click.stop="toggleStage(si)"
						>
							<LucideChevronRight
								:class="['w-3.5 h-3.5 transition-transform', expandedStages.has(si) ? 'rotate-90' : '']"
							/>
						</button>
						<span class="font-medium truncate">{{ stage.title || __("Untitled stage") }}</span>
					</button>
					<div class="opacity-0 group-hover/stage:opacity-100 flex items-center pr-1">
						<button type="button" class="p-0.5 hover:text-gray-700 text-gray-400" @click="emit('move-stage', si, -1)">
							<LucideArrowUp class="w-3.5 h-3.5" />
						</button>
						<button type="button" class="p-0.5 hover:text-gray-700 text-gray-400" @click="emit('move-stage', si, 1)">
							<LucideArrowDown class="w-3.5 h-3.5" />
						</button>
						<button type="button" class="p-0.5 hover:text-red-500 text-gray-400" @click="emit('remove-stage', si)">
							<LucideTrash2 class="w-3.5 h-3.5" />
						</button>
					</div>
				</div>

				<!-- steps -->
				<div v-if="expandedStages.has(si)" class="ml-4 space-y-0.5 mt-0.5">
					<div v-for="(step, sti) in stage.steps" :key="step.name" class="flex items-center group/step">
						<button
							type="button"
							:class="[
								'flex items-center gap-2 flex-1 min-w-0 px-3 py-1 rounded-l text-left hover:bg-gray-100',
								selectedId === step.name ? 'bg-blue-50 text-blue-700' : 'text-gray-600',
							]"
							@click="emit('select', step.name, 'step')"
						>
							<span class="w-1.5 h-1.5 rounded-full bg-gray-400 shrink-0 mt-px" />
							<span class="truncate text-sm">{{ step.title || __("Untitled step") }}</span>
						</button>
						<div class="opacity-0 group-hover/step:opacity-100 flex items-center pr-1">
							<button type="button" class="p-0.5 hover:text-gray-700 text-gray-400" @click="emit('move-step', si, sti, -1)">
								<LucideArrowUp class="w-3 h-3" />
							</button>
							<button type="button" class="p-0.5 hover:text-gray-700 text-gray-400" @click="emit('move-step', si, sti, 1)">
								<LucideArrowDown class="w-3 h-3" />
							</button>
							<button type="button" class="p-0.5 hover:text-red-500 text-gray-400" @click="emit('remove-step', si, sti)">
								<LucideTrash2 class="w-3 h-3" />
							</button>
						</div>
					</div>
					<button
						type="button"
						class="flex items-center gap-1.5 px-3 py-1 text-xs text-gray-400 hover:text-blue-600 w-full"
						@click="emit('add-step', si)"
					>
						<LucidePlus class="w-3 h-3" />
						{{ __("Add step") }}
					</button>
				</div>
			</div>
		</div>

		<button
			type="button"
			class="mt-3 flex items-center gap-1.5 px-3 py-2 text-sm text-gray-500 hover:text-blue-600 w-full"
			@click="emit('add-stage')"
		>
			<LucidePlus class="w-4 h-4" />
			{{ __("Add stage") }}
		</button>
	</div>
</template>
