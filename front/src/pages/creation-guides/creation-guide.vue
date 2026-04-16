<script setup lang="ts">
import BGuideProgressBar from "@/components/BGuideProgressBar.vue";
import BGuideResourcePanel from "@/components/BGuideResourcePanel.vue";
import BGuideSlideshow from "@/components/BGuideSlideshow.vue";
import BGuideStepCard from "@/components/BGuideStepCard.vue";
import BGuideSupplyWidget from "@/components/BGuideSupplyWidget.vue";
import { useCachedResource } from "@/composables/resource";
import { isGuest, getSessionUserInfo } from "@/composables/session";
import { BBadge, BLayout, BLayoutPage } from "@/dokos-ui";
import { createResource } from "frappe-ui";
import { computed, ref, watch } from "vue";
import { useRouter } from "vue-router";
import { useTitle } from "@vueuse/core";

const props = defineProps<{ slug: string }>();
const router = useRouter();
const userInfo = getSessionUserInfo();

const { data: guide, res } = useCachedResource<any>(
	"bookings.ui.api.get_guide",
	computed(() => ({ slug: props.slug })),
);

useTitle(computed(() => guide.value?.title ?? ""));

const completedSteps = ref<string[]>([]);
const slideshowOpen = ref(false);
const activeMode = ref<"reader" | "slideshow" | "print">("reader");

watch(
	guide,
	(g) => {
		if (g?.progress?.completed_steps) {
			completedSteps.value = g.progress.completed_steps;
		}
		if (g?.display_mode === "Slideshow") activeMode.value = "slideshow";
	},
	{ immediate: true },
);

watch(props, () => res.value?.fetch({ slug: props.slug }));

const allSteps = computed(() =>
	(guide.value?.stages ?? []).flatMap((s: any) => s.steps),
);

const markDoneResource = createResource({
	url: "bookings.ui.api.mark_step_done",
	auto: false,
	onSuccess(data: any) {
		completedSteps.value = data.completed_steps ?? [];
	},
});

const unmarkDoneResource = createResource({
	url: "bookings.ui.api.unmark_step_done",
	auto: false,
	onSuccess(data: any) {
		completedSteps.value = data.completed_steps ?? [];
	},
});

function toggleDone(stepName: string, done: boolean): void {
	if (isGuest()) return;
	if (done) {
		markDoneResource.fetch({ guide_name: guide.value.name, step_name: stepName });
	} else {
		unmarkDoneResource.fetch({ guide_name: guide.value.name, step_name: stepName });
	}
}

const difficultyTheme: Record<string, string> = {
	Beginner: "green",
	Intermediate: "orange",
	Advanced: "red",
};

// Scroll-spy: track active step
const activeStepName = ref<string | null>(null);

function scrollToStep(stepName: string): void {
	document.getElementById(`step-${stepName}`)?.scrollIntoView({ behavior: "smooth", block: "start" });
}
</script>

<template>
	<BLayout>
		<div v-if="guide">
			<!-- Slideshow overlay -->
			<BGuideSlideshow
				v-if="slideshowOpen"
				:stages="guide.stages"
				:completed-steps="completedSteps"
				:logged-in="!isGuest()"
				@close="slideshowOpen = false"
				@toggle-done="toggleDone"
			/>

			<BLayoutPage v-else>
				<!-- Hero -->
				<div class="relative -mx-4 -mt-4 mb-6 overflow-hidden rounded-b-xl" style="max-height: 400px;">
					<img
						v-if="guide.cover_image"
						:src="guide.cover_image"
						:alt="guide.title"
						class="w-full h-64 md:h-96 object-cover"
					/>
					<div v-else class="w-full h-48 bg-gradient-to-br from-blue-50 to-gray-100" />
					<div class="absolute inset-0 bg-gradient-to-t from-black/60 to-transparent flex flex-col justify-end p-6">
						<div class="flex flex-wrap items-center gap-2 mb-2">
							<BBadge
								v-if="guide.difficulty"
								:theme="difficultyTheme[guide.difficulty] ?? 'gray'"
								size="sm"
							>
								{{ guide.difficulty }}
							</BBadge>
							<span v-for="tag in guide.tags" :key="tag" class="text-xs text-white/80 bg-white/20 rounded px-2 py-0.5">
								{{ tag }}
							</span>
						</div>
						<h1 class="text-2xl md:text-3xl font-bold text-white">{{ guide.title }}</h1>
						<div class="flex items-center gap-3 mt-2 text-white/80 text-sm">
							<span>{{ guide.author_full_name }}</span>
							<span v-if="guide.estimated_duration">·</span>
							<span v-if="guide.estimated_duration" class="flex items-center gap-1">
								<LucideClock class="w-3.5 h-3.5" />
								{{ guide.estimated_duration }}s
							</span>
						</div>
					</div>
					<div class="absolute top-3 right-3 flex gap-2">
						<button
							v-if="guide.can_write"
							type="button"
							class="flex items-center gap-1.5 text-xs bg-white/90 hover:bg-white text-gray-700 px-3 py-1.5 rounded-lg shadow"
							@click="router.push({ name: 'EditCreationGuide', params: { slug: guide.slug } })"
						>
							<LucidePencil class="w-3.5 h-3.5" />
							{{ __("Edit") }}
						</button>
					</div>
				</div>

				<!-- summary -->
				<p v-if="guide.summary" class="text-gray-600 mb-5">{{ guide.summary }}</p>

				<!-- resource panel -->
				<BGuideResourcePanel v-if="guide.resources?.length" :resources="guide.resources" class="mb-5" />

				<!-- supply widget -->
				<BGuideSupplyWidget v-if="guide.supplies?.length" :supplies="guide.supplies" class="mb-5" />

				<!-- mode switcher -->
				<div class="flex gap-2 mb-6 border-b border-gray-200 pb-3">
					<button
						:class="['text-sm px-3 py-1.5 rounded-t font-medium transition-colors', activeMode === 'reader' ? 'text-blue-600 border-b-2 border-blue-600' : 'text-gray-500 hover:text-gray-700']"
						@click="activeMode = 'reader'"
					>
						{{ __("Guide") }}
					</button>
					<button
						:class="['text-sm px-3 py-1.5 rounded-t font-medium transition-colors', activeMode === 'slideshow' ? 'text-blue-600 border-b-2 border-blue-600' : 'text-gray-500 hover:text-gray-700']"
						@click="slideshowOpen = true"
					>
						<LucidePresentation class="w-4 h-4 inline mr-1" />
						{{ __("Slideshow") }}
					</button>
					<button
						:class="['text-sm px-3 py-1.5 rounded-t font-medium transition-colors', activeMode === 'print' ? 'text-blue-600 border-b-2 border-blue-600' : 'text-gray-500 hover:text-gray-700']"
						@click="() => { activeMode = 'print'; window.print(); }"
					>
						<LucidePrinter class="w-4 h-4 inline mr-1" />
						{{ __("Print") }}
					</button>
				</div>

				<!-- Stepped reader -->
				<div class="flex gap-8">
					<!-- TOC sidebar (desktop) -->
					<nav class="hidden lg:block w-56 shrink-0">
						<div class="sticky top-20 space-y-1">
							<BGuideProgressBar
								v-if="!isGuest()"
								:completed-steps="completedSteps"
								:total-steps="allSteps.length"
								class="mb-3"
							/>
							<div v-for="stage in guide.stages" :key="stage.name">
								<p class="font-semibold text-xs text-gray-500 uppercase tracking-wide px-2 py-1 mt-2">
									{{ stage.title }}
								</p>
								<button
									v-for="step in stage.steps"
									:key="step.name"
									type="button"
									:class="[
										'flex items-center gap-2 w-full text-left px-2 py-1 text-sm rounded transition-colors',
										completedSteps.includes(step.name)
											? 'text-green-600'
											: 'text-gray-600 hover:bg-gray-100',
									]"
									@click="scrollToStep(step.name)"
								>
									<span :class="['w-2 h-2 rounded-full shrink-0', completedSteps.includes(step.name) ? 'bg-green-500' : 'bg-gray-300']" />
									{{ step.title }}
								</button>
							</div>
						</div>
					</nav>

					<!-- content -->
					<div class="flex-1 min-w-0 space-y-10">
						<div v-for="stage in guide.stages" :key="stage.name">
							<h2 class="text-xl font-bold text-gray-900 mb-2">{{ stage.title }}</h2>
							<div
								v-if="stage.description"
								class="ql-editor text-gray-600 mb-4"
								v-html="stage.description"
							/>
							<div class="space-y-5">
								<BGuideStepCard
									v-for="(step, idx) in stage.steps"
									:key="step.name"
									:step="step"
									:step-number="idx + 1"
									:done="completedSteps.includes(step.name)"
									:logged-in="!isGuest()"
									@toggle-done="toggleDone"
								/>
							</div>
						</div>
					</div>
				</div>

				<!-- footer actions -->
				<div class="flex items-center justify-between mt-10 pt-6 border-t border-gray-200">
					<button
						type="button"
						class="flex items-center gap-2 text-sm text-gray-500 hover:text-gray-700"
						@click="navigator.share?.({ url: location.href, title: guide.title })"
					>
						<LucideShare2 class="w-4 h-4" />
						{{ __("Share") }}
					</button>

					<button
						v-if="!isGuest() && guide.open_to_community && !guide.can_write"
						type="button"
						class="text-sm text-blue-600 hover:underline"
					>
						{{ __("Suggest a change") }}
					</button>
				</div>
			</BLayoutPage>
		</div>

		<BLayoutPage v-else>
			<div class="flex justify-center py-20">
				<div class="animate-spin rounded-full h-10 w-10 border-b-2 border-blue-600" />
			</div>
		</BLayoutPage>
	</BLayout>
</template>
