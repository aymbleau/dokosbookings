<script setup lang="ts">
import BGuideSupplyRow from "@/components/BGuideSupplyRow.vue";
import type { Supply } from "@/components/BGuideSupplyRow.vue";
import { formatDuration } from "@/composables/datetime";
import { computed } from "vue";

export interface Attachment {
	name: string;
	file_url: string;
	file_name?: string;
	image_type?: "Before" | "After";
}

export interface Step {
	name: string;
	idx: number;
	title: string;
	instructions?: string;
	estimated_duration?: number;
	tip?: string;
	supplies?: Supply[];
	attachments?: Attachment[];
}

const props = defineProps<{
	step: Step;
	stepNumber: number;
	done?: boolean;
	loggedIn?: boolean;
}>();

const emit = defineEmits<{
	(e: "toggle-done", stepName: string, done: boolean): void;
}>();

const beforeImages = computed(() =>
	(props.step.attachments ?? []).filter((a) =>
		/\.(jpe?g|png|webp|gif)$/i.test(a.file_url ?? "") && (a.image_type ?? "After") === "Before",
	),
);

const afterImages = computed(() =>
	(props.step.attachments ?? []).filter((a) =>
		/\.(jpe?g|png|webp|gif)$/i.test(a.file_url ?? "") && (a.image_type ?? "After") === "After",
	),
);
</script>

<template>
	<div
		:id="`step-${step.name}`"
		:class="[
			'rounded-lg border transition-colors duration-200 print:break-inside-avoid',
			done ? 'border-green-400 bg-green-50/30' : 'border-gray-200 bg-white',
		]"
	>
		<!-- header -->
		<div class="flex items-start justify-between px-5 pt-5 pb-3">
			<div>
				<span class="text-xs font-semibold text-gray-400 uppercase tracking-wide">
					{{ __("Step {0}", [stepNumber]) }}
				</span>
				<h3 :class="['text-base font-semibold mt-1', done ? 'line-through text-gray-400' : 'text-gray-900']">
					{{ step.title }}
				</h3>
			</div>
			<span v-if="step.estimated_duration" class="text-xs text-gray-400 flex items-center gap-1 shrink-0 ml-4 mt-1">
				<LucideClock class="w-3.5 h-3.5" />
				{{ formatDuration(step.estimated_duration) }}
			</span>
		</div>

		<!-- supplies -->
		<div v-if="step.supplies?.length" class="px-5 mb-5">
			<p class="text-xs font-semibold text-gray-400 uppercase tracking-wide mb-2">
				{{ __("Supplies for this step") }}
			</p>
			<div class="space-y-1">
				<BGuideSupplyRow
					v-for="s in step.supplies"
					:key="s.name ?? s.item_name"
					:supply="s"
					:readonly="true"
				/>
			</div>
		</div>

		<!-- before images -->
		<div v-if="beforeImages.length" class="px-5 mb-5">
			<p class="text-xs font-semibold text-gray-400 uppercase tracking-wide mb-2">
				{{ __("Before") }}
			</p>
			<div class="grid grid-cols-2 gap-3">
				<a
					v-for="img in beforeImages"
					:key="img.name"
					:href="img.file_url"
					target="_blank"
					class="block aspect-video overflow-hidden rounded-lg border border-gray-100"
				>
					<img
						:src="img.file_url"
						:alt="img.file_name ?? ''"
						class="w-full h-full object-cover hover:scale-105 transition-transform"
					/>
				</a>
			</div>
		</div>

		<!-- instructions -->
		<div
			v-if="step.instructions"
			class="ql-editor prose-f px-5 pb-5 text-sm text-gray-700"
			v-html="step.instructions"
		/>

		<!-- tip / warning -->
		<div
			v-if="step.tip"
			class="mx-5 mb-5 border-l-4 border-amber-400 bg-amber-50 px-4 py-3 rounded-r text-sm text-amber-800 flex items-start gap-2"
		>
			<LucideAlertTriangle class="w-4 h-4 shrink-0 mt-0.5" />
			{{ step.tip }}
		</div>

		<!-- after images -->
		<div v-if="afterImages.length" class="px-5 mb-5">
			<p class="text-xs font-semibold text-gray-400 uppercase tracking-wide mb-2">
				{{ __("After") }}
			</p>
			<div class="grid grid-cols-2 gap-3">
				<a
					v-for="img in afterImages"
					:key="img.name"
					:href="img.file_url"
					target="_blank"
					class="block aspect-video overflow-hidden rounded-lg border border-gray-100"
				>
					<img
						:src="img.file_url"
						:alt="img.file_name ?? ''"
						class="w-full h-full object-cover hover:scale-105 transition-transform"
					/>
				</a>
			</div>
		</div>

		<!-- mark done -->
		<div v-if="loggedIn" class="print:hidden flex justify-end px-5 pb-5 pt-1 border-t border-gray-100 mt-1">
			<label class="flex items-center gap-2 cursor-pointer select-none text-sm text-gray-600 hover:text-gray-900">
				<input
					type="checkbox"
					:checked="done"
					class="w-4 h-4 rounded text-green-500 cursor-pointer"
					@change="emit('toggle-done', step.name, !done)"
				/>
				{{ __("Mark as done") }}
			</label>
		</div>
	</div>
</template>
