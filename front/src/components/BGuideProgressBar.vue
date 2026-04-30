<script setup lang="ts">
import { computed } from "vue";

const props = defineProps<{
	completedSteps: string[];
	totalSteps: number;
	currentStageTitle?: string;
	currentStageIndex?: number;
	totalStages?: number;
}>();

const percent = computed(() =>
	props.totalSteps > 0
		? Math.round((props.completedSteps.length / props.totalSteps) * 100)
		: 0,
);
</script>

<template>
	<div class="flex items-center gap-3 py-2 px-1 text-sm text-gray-600">
		<span class="shrink-0 font-medium">
			{{ __("{0} / {1} steps", [completedSteps.length, totalSteps]) }}
		</span>
		<div class="flex-1 h-2 bg-gray-200 rounded-full overflow-hidden">
			<div
				class="h-full bg-green-500 rounded-full transition-all duration-300"
				:style="{ width: percent + '%' }"
			/>
		</div>
		<span class="shrink-0 text-gray-400">{{ percent }}%</span>
	</div>
</template>
