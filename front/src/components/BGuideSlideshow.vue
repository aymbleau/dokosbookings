<script setup lang="ts">
import BGuideSupplyRow from "@/components/BGuideSupplyRow.vue";
import type { Supply } from "@/components/BGuideSupplyRow.vue";
import type { Step } from "@/components/BGuideStepCard.vue";
import { computed, onMounted, onUnmounted, ref } from "vue";

interface FlatSlide {
	type: "stage" | "step";
	stageTitle?: string;
	stageDescription?: string;
	step?: Step;
	stepNumber?: number;
	stageIndex: number;
}

const props = defineProps<{
	stages: {
		name: string;
		title: string;
		description?: string;
		steps: Step[];
	}[];
	completedSteps?: string[];
	loggedIn?: boolean;
}>();

const emit = defineEmits<{
	(e: "close"): void;
	(e: "toggle-done", stepName: string, done: boolean): void;
}>();

// Build flat slide list
const slides = computed<FlatSlide[]>(() => {
	const result: FlatSlide[] = [];
	let stepNumber = 0;
	(props.stages || []).forEach((stage, si) => {
		result.push({ type: "stage", stageTitle: stage.title, stageDescription: stage.description, stageIndex: si });
		(stage.steps || []).forEach((step) => {
			stepNumber++;
			result.push({ type: "step", step, stepNumber, stageIndex: si });
		});
	});
	return result;
});

const current = ref(0);
const suppliesOpen = ref(false);
const totalSteps = computed(() => slides.value.filter((s) => s.type === "step").length);

const currentStepSupplies = computed<Supply[]>(() => {
	const s = slides.value[current.value];
	return s?.type === "step" ? s.step?.supplies ?? [] : [];
});

function next(): void {
	if (current.value < slides.value.length - 1) current.value++;
}
function prev(): void {
	if (current.value > 0) current.value--;
}

function onKey(e: KeyboardEvent): void {
	if (e.key === "ArrowRight") next();
	else if (e.key === "ArrowLeft") prev();
	else if (e.key === "Escape") emit("close");
}

onMounted(() => window.addEventListener("keydown", onKey));
onUnmounted(() => window.removeEventListener("keydown", onKey));
</script>

<template>
	<div class="fixed inset-0 bg-gray-900 text-white z-50 flex flex-col select-none">
		<!-- top bar -->
		<div class="flex items-center justify-between px-6 py-3 border-b border-white/10 shrink-0">
			<button type="button" class="flex items-center gap-2 text-sm text-white/70 hover:text-white" @click="emit('close')">
				<LucideX class="w-5 h-5" />
				{{ __("Exit") }}
			</button>
			<span class="text-sm font-medium">
				{{ slides[current]?.stageTitle ?? props.stages?.[slides[current]?.stageIndex ?? 0]?.title }}
			</span>
			<button
				type="button"
				class="flex items-center gap-1.5 text-sm text-white/70 hover:text-white"
				@click="suppliesOpen = !suppliesOpen"
			>
				<LucidePackage class="w-4 h-4" />
				{{ __("Supplies") }}
			</button>
		</div>

		<!-- slide area -->
		<div class="flex-1 overflow-y-auto flex flex-col items-center justify-center px-6 py-8 text-center max-w-3xl mx-auto w-full">
			<!-- stage slide -->
			<template v-if="slides[current]?.type === 'stage'">
				<h2 class="text-3xl font-bold mb-4">{{ slides[current].stageTitle }}</h2>
				<div
					v-if="slides[current].stageDescription"
					class="ql-editor text-white/70 text-base"
					v-html="slides[current].stageDescription"
				/>
			</template>

			<!-- step slide -->
			<template v-else-if="slides[current]?.step">
				<p class="text-sm text-white/50 mb-2">
					{{ __("Step {0} of {1}", [slides[current].stepNumber, totalSteps]) }}
				</p>
				<h2 class="text-2xl font-bold mb-6">{{ slides[current].step!.title }}</h2>

				<div
					v-if="slides[current].step!.instructions"
					class="ql-editor text-white/80 text-base text-left w-full mb-4"
					v-html="slides[current].step!.instructions"
				/>

				<div
					v-if="slides[current].step!.tip"
					class="border border-amber-400/50 bg-amber-400/10 rounded px-4 py-2 text-amber-300 text-sm flex items-start gap-2 w-full text-left mb-4"
				>
					<LucideAlertTriangle class="w-4 h-4 shrink-0 mt-0.5" />
					{{ slides[current].step!.tip }}
				</div>

				<label
					v-if="loggedIn"
					class="flex items-center gap-2 cursor-pointer text-sm text-white/60 hover:text-white mt-2"
				>
					<input
						type="checkbox"
						:checked="completedSteps?.includes(slides[current].step!.name)"
						class="w-4 h-4 rounded"
						@change="emit('toggle-done', slides[current].step!.name, !completedSteps?.includes(slides[current].step!.name))"
					/>
					{{ __("Mark as done") }}
				</label>
			</template>
		</div>

		<!-- bottom nav -->
		<div class="shrink-0 border-t border-white/10 px-6 py-4 flex items-center justify-between">
			<button
				type="button"
				:disabled="current === 0"
				class="flex items-center gap-1.5 text-sm disabled:opacity-30 hover:text-white/80 transition-opacity"
				@click="prev"
			>
				<LucideChevronLeft class="w-5 h-5" />
				{{ __("Prev") }}
			</button>

			<div class="flex gap-1.5">
				<button
					v-for="(_, i) in slides"
					:key="i"
					type="button"
					:class="['w-2 h-2 rounded-full transition-colors', i === current ? 'bg-white' : 'bg-white/30']"
					@click="current = i"
				/>
			</div>

			<button
				type="button"
				:disabled="current === slides.length - 1"
				class="flex items-center gap-1.5 text-sm disabled:opacity-30 hover:text-white/80 transition-opacity"
				@click="next"
			>
				{{ __("Next") }}
				<LucideChevronRight class="w-5 h-5" />
			</button>
		</div>

		<!-- supplies drawer -->
		<Transition name="slide-right">
			<div
				v-if="suppliesOpen"
				class="fixed right-0 top-0 h-full w-80 bg-gray-900 border-l border-white/10 flex flex-col z-10"
			>
				<div class="flex items-center justify-between px-4 py-3 border-b border-white/10">
					<span class="font-medium text-sm">{{ __("Supplies") }}</span>
					<button type="button" class="text-white/50 hover:text-white" @click="suppliesOpen = false">
						<LucideX class="w-4 h-4" />
					</button>
				</div>
				<div class="flex-1 overflow-y-auto p-4">
					<div v-if="currentStepSupplies.length">
						<p class="text-xs text-white/50 uppercase font-semibold mb-2">{{ __("This step") }}</p>
						<BGuideSupplyRow v-for="s in currentStepSupplies" :key="s.name ?? s.item_name" :supply="s" :readonly="true" />
					</div>
				</div>
			</div>
		</Transition>
	</div>
</template>

<style scoped>
.slide-right-enter-active,
.slide-right-leave-active {
	transition: transform 0.2s ease;
}
.slide-right-enter-from,
.slide-right-leave-to {
	transform: translateX(100%);
}
</style>
