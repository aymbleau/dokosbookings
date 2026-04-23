<script setup lang="ts">
import BGuideSupplyRow from "@/components/BGuideSupplyRow.vue";
import type { Supply } from "@/components/BGuideSupplyRow.vue";
import type { Step } from "@/components/BGuideStepCard.vue";
import { computed, onMounted, onUnmounted, ref, watch } from "vue";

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

const slides = ref<FlatSlide[]>([]);

function paginateSlides() {
	const raw: FlatSlide[] = [];
	let stepNumber = 0;
	(props.stages || []).forEach((stage, si) => {
		raw.push({ type: "stage", stageTitle: stage.title, stageDescription: stage.description, stageIndex: si });
		(stage.steps || []).forEach((step) => {
			stepNumber++;
			raw.push({ type: "step", step, stepNumber, stageIndex: si });
		});
	});

	const div = document.createElement("div");
	div.className = "ql-editor text-base text-left w-full";
	div.style.position = "absolute";
	div.style.visibility = "hidden";
	div.style.width = "100%";
	div.style.maxWidth = "768px"; // max-w-3xl
	div.style.padding = "0 24px"; // px-6
	div.style.left = "-9999px";
	document.body.appendChild(div);

	const result: FlatSlide[] = [];
	for (const slide of raw) {
		if (slide.type === "step" && slide.step?.instructions) {
			const hasImages = slide.step.attachments && slide.step.attachments.some(a => /\.(jpe?g|png|webp|gif)$/i.test(a.file_url ?? ""));
			const maxHeight = Math.max(250, window.innerHeight - 300 - (hasImages ? 280 : 0));

			const temp = document.createElement("div");
			temp.innerHTML = slide.step.instructions;
			
			const chunks: string[] = [];
			let currentChunk = "";
			div.innerHTML = "";
			
			for (const child of Array.from(temp.childNodes)) {
				div.appendChild(child.cloneNode(true));
				const childHtml = (child as Element).outerHTML || child.textContent || "";
				if (div.scrollHeight > maxHeight && currentChunk.length > 0) {
					chunks.push(currentChunk);
					div.innerHTML = "";
					div.appendChild(child.cloneNode(true));
					currentChunk = childHtml;
				} else {
					currentChunk += childHtml;
				}
			}
			if (currentChunk) chunks.push(currentChunk);

			if (chunks.length > 1) {
				chunks.forEach(chunk => {
					result.push({
						...slide,
						step: { ...slide.step!, instructions: chunk }
					});
				});
			} else {
				result.push(slide);
			}
		} else {
			result.push(slide);
		}
	}
	document.body.removeChild(div);
	slides.value = result;
}

watch(() => props.stages, paginateSlides, { deep: true });

const current = ref(0);
const suppliesOpen = ref(false);
const totalSteps = computed(() => {
	let max = 0;
	slides.value.forEach(s => {
		if (s.stepNumber && s.stepNumber > max) max = s.stepNumber;
	});
	return max;
});

const currentStepSupplies = computed<Supply[]>(() => {
	const s = slides.value[current.value];
	return s?.type === "step" ? s.step?.supplies ?? [] : [];
});

const currentBeforeImages = computed(() => {
	const s = slides.value[current.value];
	if (s?.type === "step" && s.step?.attachments) {
		return s.step.attachments.filter(a => /\.(jpe?g|png|webp|gif)$/i.test(a.file_url ?? "") && (a.image_type ?? "After") === "Before");
	}
	return [];
});

const currentAfterImages = computed(() => {
	const s = slides.value[current.value];
	if (s?.type === "step" && s.step?.attachments) {
		return s.step.attachments.filter(a => /\.(jpe?g|png|webp|gif)$/i.test(a.file_url ?? "") && (a.image_type ?? "After") === "After");
	}
	return [];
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

onMounted(() => {
	window.addEventListener("keydown", onKey);
	window.addEventListener("resize", paginateSlides);
	paginateSlides();
});
onUnmounted(() => {
	window.removeEventListener("keydown", onKey);
	window.removeEventListener("resize", paginateSlides);
});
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
				<p class="text-sm text-white/50 mb-2 shrink-0">
					{{ __("Step {0} of {1}", [slides[current].stepNumber, totalSteps]) }}
				</p>
				<h2 class="text-2xl font-bold mb-6 shrink-0">{{ slides[current].step!.title }}</h2>

				<div v-if="currentBeforeImages.length || currentAfterImages.length" class="flex gap-4 w-full mb-6 justify-center shrink-0">
					<div v-if="currentBeforeImages.length" class="flex-1 max-w-[50%]">
						<p class="text-xs text-white/50 uppercase font-semibold mb-2">{{ __("Before") }}</p>
						<img v-for="img in currentBeforeImages" :key="img.file_url" :src="img.file_url" class="w-full h-auto rounded object-cover max-h-64 mb-2" />
					</div>
					<div v-if="currentAfterImages.length" class="flex-1 max-w-[50%]">
						<p class="text-xs text-white/50 uppercase font-semibold mb-2">{{ __("After") }}</p>
						<img v-for="img in currentAfterImages" :key="img.file_url" :src="img.file_url" class="w-full h-auto rounded object-cover max-h-64 mb-2" />
					</div>
				</div>

				<div
					v-if="slides[current].step!.instructions"
					class="ql-editor text-white/80 text-base text-left w-full mb-4 shrink-0"
					v-html="slides[current].step!.instructions"
				/>

				<div
					v-if="slides[current].step!.tip"
					class="border border-amber-400/50 bg-amber-400/10 rounded px-4 py-2 text-amber-300 text-sm flex items-start gap-2 w-full text-left mb-4 shrink-0"
				>
					<LucideAlertTriangle class="w-4 h-4 shrink-0 mt-0.5" />
					{{ slides[current].step!.tip }}
				</div>

				<label
					v-if="loggedIn"
					class="flex items-center gap-2 cursor-pointer text-sm text-white/60 hover:text-white mt-2 shrink-0"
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

			<div class="flex gap-1.5 flex-wrap justify-center max-w-[50%]">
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
