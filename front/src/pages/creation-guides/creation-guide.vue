<script setup lang="ts">
import BGuideProgressBar from "@/components/BGuideProgressBar.vue";
import BGuideResourcePanel from "@/components/BGuideResourcePanel.vue";
import BGuideSlideshow from "@/components/BGuideSlideshow.vue";
import BGuideStepCard from "@/components/BGuideStepCard.vue";
import BGuideSupplyWidget from "@/components/BGuideSupplyWidget.vue";
import { getSessionUserInfo, isGuest } from "@/composables/session";
import { BBadge, BButton, BHeader, BHeader2, BHeaderActions, BLayout, BLayoutPage } from "@/dokos-ui";
import { createResource } from "frappe-ui";
import { computed, onMounted, ref, watch } from "vue";
import { useRouter } from "vue-router";
import { useTitle } from "@vueuse/core";

const props = defineProps<{ slug: string }>();
const router = useRouter();
const userInfo = getSessionUserInfo();
const isLoggedIn = computed(() => !isGuest());

// Use a plain createResource (not cached) so navigating back after editing always shows fresh data
const guide = ref<any>(null);
const loading = ref(true);

const guideRes = createResource({
	url: "bookings.ui.api.get_guide",
	auto: false,
	onSuccess(data: any) {
		guide.value = data;
		loading.value = false;
		if (data?.progress?.completed_steps) {
			completedSteps.value = data.progress.completed_steps;
		}
	},
	onError() {
		loading.value = false;
	},
});

function fetchGuide(): void {
	loading.value = true;
	guideRes.fetch({ slug: props.slug });
}

onMounted(fetchGuide);
watch(() => props.slug, fetchGuide);

useTitle(computed(() => guide.value?.title ?? ""));

const completedSteps = ref<string[]>([]);
const slideshowOpen = ref(false);

const allSteps = computed(() =>
	(guide.value?.stages ?? []).flatMap((s: any) => s.steps ?? []),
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
	if (!isLoggedIn.value) return;
	if (done) {
		markDoneResource.fetch({ guide_name: guide.value.name, step_name: stepName });
	} else {
		unmarkDoneResource.fetch({ guide_name: guide.value.name, step_name: stepName });
	}
}

const toggleFavoriteResource = createResource({
	url: "bookings.ui.api.toggle_favorite",
	auto: false,
	onSuccess(data: any) {
		if (guide.value) {
			guide.value.is_favorited = data.is_favorited;
			guide.value.favorites_count = data.favorites_count;
		}
	},
});

function toggleFavorite() {
	if (!isLoggedIn.value || !guide.value) return;
	toggleFavoriteResource.fetch({
		guide_name: guide.value.name,
		add: guide.value.is_favorited ? "No" : "Yes",
	});
}

const difficultyTheme: Record<string, string> = {
	Beginner: "green",
	Intermediate: "orange",
	Advanced: "red",
};

function scrollToStep(stepName: string): void {
	document.getElementById(`step-${stepName}`)?.scrollIntoView({ behavior: "smooth", block: "start" });
}

import JSZip from "jszip";


function printPage(event: MouseEvent): void {

	const button = event.currentTarget as HTMLButtonElement;
	button.disabled = true;
	const icon = button.querySelector('svg');
	const originalIcon = icon?.outerHTML ?? '';
	button.innerHTML = `
	<svg class="w-4 h-4 animate-spin" xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24">
		<circle class="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" stroke-width="4"/>
		<path class="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8v8z"/>
	</svg>
	${__("Generating...")}
	`;

  import("html2canvas-pro").then(async (html2canvasPro) => {
    import("jspdf").then(async ({ jsPDF }) => {
      const element = document.getElementById("pdf-content");
      if (!element) return;

      const clonedElement = element.cloneNode(true) as HTMLElement;
      clonedElement.querySelectorAll('.print\\:hidden').forEach(el => el.remove());
      clonedElement.querySelectorAll('.print\\:block').forEach(el => {
        el.classList.remove('hidden');
        (el as HTMLElement).style.display = 'block';
      });

      clonedElement.style.position = 'absolute';
      clonedElement.style.left = '-9999px';
      clonedElement.style.width = '1200px';
      document.body.appendChild(clonedElement);

      try {
        const pdf = new jsPDF({ unit: 'mm', format: 'a4', orientation: 'portrait' });
        const pageWidth = pdf.internal.pageSize.getWidth();
        const pageHeight = pdf.internal.pageSize.getHeight();
        const margin = 15;
        const contentWidth = pageWidth - margin * 2;
        const availablePageHeight = pageHeight - margin * 2;

        // Grab all direct block-level children as the split candidates
        const blocks = Array.from(clonedElement.querySelectorAll<HTMLElement>(
          '#pdf-content > *, #pdf-content > * > *'
        ));

       // Mark split points programmatically on the clone — no template changes needed
		const pdfBlocks: HTMLElement[] = Array.from(
		clonedElement.querySelectorAll<HTMLElement>([
			// top-level sections (cover, meta, summary, resources, supplies)
			':scope > section',
			// the h1 title shown in print
			':scope > h1',
			// mode switcher row (print:hidden so will be removed anyway)
			':scope > div.flex.gap-2',
			// each stage block inside the stepped reader
			':scope > div.flex.gap-8 > div.flex-1 > div',
		].join(', '))
		);

        let currentY = margin;
        let isFirstPage = true;

        for (const block of pdfBlocks) {
          // Skip invisible elements
          if (block.offsetHeight === 0 || block.offsetWidth === 0) continue;

          const blockCanvas = await html2canvasPro.default(block, {
            scale: 2,
            useCORS: true,
          });

          if (blockCanvas.width === 0 || blockCanvas.height === 0) continue;

          const blockHeightMm = (blockCanvas.height * contentWidth) / blockCanvas.width;
          const imgData = blockCanvas.toDataURL('image/jpeg', 0.98);

          // If this block doesn't fit on the current page, start a new one
          if (!isFirstPage && currentY + blockHeightMm > pageHeight - margin) {
            pdf.addPage();
            currentY = margin;
          }

          pdf.addImage(imgData, 'JPEG', margin, currentY, contentWidth, blockHeightMm);
          currentY += blockHeightMm + 3; // 3mm gap between blocks
          isFirstPage = false;
        }

        const filename = `${guide.value?.title || 'Guide'}.pdf`;

        if (guide.value?.supplies?.some((s: any) => s.file)) {
          const { default: JSZip } = await import('jszip');
          const zip = new JSZip();
          zip.file(filename, pdf.output('arraybuffer'));

          const fileFolder = zip.folder("Files");
          for (const supply of guide.value.supplies) {
            if (supply.file) {
              try {
                const res = await fetch(supply.file);
                if (res.ok) fileFolder?.file(supply.file.split("/").pop() || "file", await res.blob());
              } catch (e) {
                console.error("Failed to fetch file:", supply.file, e);
              }
            }
          }

          const content = await zip.generateAsync({ type: "blob" });
          const link = document.createElement("a");
          link.href = URL.createObjectURL(content);
          link.download = `${guide.value?.title || 'Guide'}.zip`;
          link.click();
        } else {
          pdf.save(filename);
        }
      } finally {
        document.body.removeChild(clonedElement);
		button.disabled = false;
		button.innerHTML = `${originalIcon} ${__("Print")}`;
      }
    });
  });
}
</script>

<template>
	<BLayout>
		<!--
			Slideshow: teleported to <body> so it sits at the root stacking context,
			above all layout panels (BLayout uses overflow-auto which traps z-index).
		-->
		<Teleport to="body">
			<BGuideSlideshow
				v-if="slideshowOpen && guide"
				:stages="guide.stages"
				:completed-steps="completedSteps"
				:logged-in="isLoggedIn"
				@close="slideshowOpen = false"
				@toggle-done="toggleDone"
			/>
		</Teleport>

		<BLayoutPage v-if="guide">
			<div id="pdf-content">
				<!-- Page header -->
				<div class="print:hidden">
					<BHeader :back-to="{ name: 'CreationGuides' }" :title="guide.title">
						<BHeaderActions>
							<BBadge
								v-if="guide.difficulty"
								:theme="difficultyTheme[guide.difficulty] ?? 'gray'"
							>
								{{ guide.difficulty }}
							</BBadge>
							<BButton
								v-if="guide.can_write && userInfo.data?.can_create_guide"
								variant="ghost"
								@click="router.push({ name: 'EditCreationGuide', params: { slug: guide.slug } })"
							>
								{{ __("Edit") }}
							</BButton>
						</BHeaderActions>
					</BHeader>
				</div>

				<h1 class="hidden print:block text-3xl font-bold mb-4">{{ guide.title }}</h1>

				<!-- Cover image -->
				<section v-if="guide.cover_image" class="mb-6">
					<img
						:src="guide.cover_image"
						:alt="guide.title"
						class="w-full rounded-lg object-cover max-h-72"
					/>
				</section>

				<!-- Meta: author, duration, tags -->
				<section class="flex flex-wrap items-center gap-3 mb-6 text-sm text-gray-500">
					<span v-if="guide.author_full_name">{{ guide.author_full_name }}</span>
					<span v-if="guide.estimated_duration" class="flex items-center gap-1">
						<LucideClock class="w-3.5 h-3.5" />
						{{ guide.estimated_duration }}s
					</span>
					<span
						v-for="tag in guide.tags"
						:key="tag"
						class="bg-gray-100 text-gray-600 rounded-full px-2.5 py-0.5 text-xs"
					>
						{{ tag }}
					</span>
					
					<div class="ml-auto flex items-center gap-2">
						<button
							v-if="isLoggedIn"
							type="button"
							class="print:hidden flex items-center gap-1.5 px-3 py-1.5 rounded-full border transition-colors"
							:class="guide.is_favorited ? 'bg-rose-50 border-rose-200 text-rose-500' : 'border-gray-200 hover:border-rose-300 hover:text-rose-500 text-gray-600'"
							@click="toggleFavorite"
							:disabled="toggleFavoriteResource.loading"
						>
							<LucideHeart class="w-3.5 h-3.5 shrink-0" :color="guide.is_favorited ? '#f43f5e' : 'none'" />
							<span>{{ guide.favorites_count || 0 }}</span>
						</button>
						<span v-else class="flex items-center gap-1.5 px-3 py-1.5 rounded-full border border-gray-200 text-gray-500">
							<LucideHeart class="w-3.5 h-3.5 shrink-0" :color="guide.is_favorited ? '#f43f5e' : 'none'" />
							<span>{{ guide.favorites_count || 0 }}</span>
						</span>
					</div>
				</section>

				<!-- Summary -->
				<section v-if="guide.summary" class="mb-6">
					<div class="ql-editor text-gray-600 p-0" v-html="guide.summary" />
				</section>

				<!-- Resource panel -->
				<section v-if="guide.resources?.length" class="mb-6">
					<BGuideResourcePanel :resources="guide.resources" />
				</section>

				<!-- Supply widget -->
				<section v-if="guide.supplies?.length" class="mb-6">
					<BGuideSupplyWidget :supplies="guide.supplies" />
				</section>

				<!-- Mode switcher -->
				<div class="print:hidden flex gap-2 mb-6 border-b border-gray-200 pb-3">
					<button
						type="button"
						class="text-sm px-3 py-1.5 font-medium transition-colors text-blue-600 border-b-2 border-blue-600"
					>Print
						{{ __("Guide") }}
					</button>
					<button
						type="button"
						class="text-sm px-3 py-1.5 font-medium transition-colors text-gray-500 hover:text-gray-700 flex items-center gap-1"
						@click="slideshowOpen = true"
					>
						<LucidePresentation class="w-4 h-4" />
						{{ __("Slideshow") }}
					</button>
					<button
						type="button"
						class="text-sm px-3 py-1.5 font-medium transition-colors text-gray-500 hover:text-gray-700 flex items-center gap-1"
						@click="printPage"
					>
						<LucidePrinter class="w-4 h-4" />
						{{ __("Print") }}
					</button>
				</div>

				<!-- Stepped reader -->
				<div class="flex gap-8">
					<!-- TOC sidebar (desktop) -->
					<nav class="print:hidden hidden lg:block w-52 shrink-0">
						<div class="sticky top-20 space-y-1">
							<BGuideProgressBar
								v-if="isLoggedIn"
								:completed-steps="completedSteps"
								:total-steps="allSteps.length"
								class="mb-3"
							/>
							<div v-for="stage in guide.stages" :key="stage.name">
								<p class="font-semibold text-xs text-gray-400 uppercase tracking-wide px-2 py-1 mt-2">
									{{ stage.title }}
								</p>
								<button
									v-for="step in (stage.steps ?? [])"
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

					<!-- Content -->
					<div class="flex-1 min-w-0 space-y-10">
						<div v-for="stage in guide.stages" :key="stage.name">
							<h2 class="text-xl font-bold text-gray-900 mb-3">{{ stage.title }}</h2>
							<div
								v-if="stage.description"
								class="ql-editor text-gray-600 mb-5"
								v-html="stage.description"
							/>
							<div class="space-y-6">
								<BGuideStepCard
									v-for="(step, idx) in (stage.steps ?? [])"
									:key="step.name"
									:step="step"
									:step-number="idx + 1"
									:done="completedSteps.includes(step.name)"
									:logged-in="isLoggedIn"
									@toggle-done="toggleDone"
								/>
							</div>
						</div>
					</div>
				</div>

				<!-- Footer actions -->
				<div class="print:hidden flex items-center justify-between mt-10 pt-6 border-t border-gray-200">
					<button
						type="button"
						class="flex items-center gap-2 text-sm text-gray-500 hover:text-gray-700"
						@click="navigator.share?.({ url: location.href, title: guide.title })"
					>
						<LucideShare2 class="w-4 h-4" />
						{{ __("Share") }}
					</button>
					<button
						v-if="isLoggedIn && guide.open_to_community && !guide.can_write && userInfo.data?.can_create_guide"
						type="button"
						class="text-sm text-blue-600 hover:underline"
					>
						{{ __("Suggest a change") }}
					</button>
				</div>
			</div>
		</BLayoutPage>

		<BLayoutPage v-else>
			<div class="flex justify-center py-20">
				<div class="animate-spin rounded-full h-10 w-10 border-b-2 border-blue-600" />
			</div>
		</BLayoutPage>
	</BLayout>
</template>

<style scoped>
@media print {
	@page {
		margin: 0 !important;
	}
	:deep(.dokos-ui-layout-page), :deep(.dokos-ui-layout) {
		padding: 2cm !important;
		margin: 0 !important;
		background: white !important;
		height: auto !important;
		min-height: auto !important;
		overflow: visible !important;
		display: block !important;
	}
	:deep(body), :deep(html) {
		background: white !important;
		-webkit-print-color-adjust: exact;
		print-color-adjust: exact;
		height: auto !important;
		overflow: visible !important;
	}
	.print\:hidden {
		display: none !important;
	}
	.space-y-10 > * {
		break-inside: avoid;
	}
}
</style>

