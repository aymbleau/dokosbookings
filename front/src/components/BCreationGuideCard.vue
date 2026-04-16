<script setup lang="ts">
import { BBadge } from "@/dokos-ui";
import { formatDuration } from "@/composables/datetime";
import { RouterLink } from "vue-router";

const props = defineProps<{
	guide: {
		slug: string;
		title: string;
		cover_image?: string;
		difficulty?: string;
		estimated_duration?: number;
		author_full_name?: string;
		tags?: string[];
	};
}>();

const difficultyTheme = {
	Beginner: "green",
	Intermediate: "orange",
	Advanced: "red",
} as const;
</script>

<template>
	<RouterLink
		:to="{ name: 'CreationGuide', params: { slug: guide.slug } }"
		class="group block rounded-lg border border-gray-200 overflow-hidden shadow-sm hover:shadow-md transition-shadow bg-white"
	>
		<div class="aspect-video relative overflow-hidden bg-gradient-to-br from-gray-100 to-gray-200">
			<img
				v-if="guide.cover_image"
				:src="guide.cover_image"
				:alt="guide.title"
				class="w-full h-full object-cover group-hover:scale-105 transition-transform duration-300"
			/>
			<div v-else class="w-full h-full flex items-center justify-center">
				<span class="text-4xl font-bold text-gray-400 select-none">
					{{ guide.title?.[0]?.toUpperCase() ?? "?" }}
				</span>
			</div>
			<BBadge
				v-if="guide.difficulty"
				:theme="difficultyTheme[guide.difficulty as keyof typeof difficultyTheme] ?? 'gray'"
				size="sm"
				class="absolute top-2 right-2"
			>
				{{ guide.difficulty }}
			</BBadge>
		</div>

		<div class="p-4 flex flex-col gap-2">
			<h3 class="font-semibold text-gray-900 line-clamp-2 leading-snug">
				{{ guide.title }}
			</h3>

			<div class="flex items-center gap-3 text-sm text-gray-500">
				<span v-if="guide.author_full_name" class="flex items-center gap-1">
					<LucideUser class="w-3.5 h-3.5" />
					{{ guide.author_full_name }}
				</span>
				<span v-if="guide.estimated_duration" class="flex items-center gap-1">
					<LucideClock class="w-3.5 h-3.5" />
					{{ formatDuration(guide.estimated_duration) }}
				</span>
			</div>

			<div v-if="guide.tags?.length" class="flex flex-wrap gap-1">
				<span
					v-for="tag in guide.tags.slice(0, 3)"
					:key="tag"
					class="text-xs bg-gray-100 text-gray-600 rounded px-2 py-0.5"
				>
					{{ tag }}
				</span>
			</div>
		</div>
	</RouterLink>
</template>
