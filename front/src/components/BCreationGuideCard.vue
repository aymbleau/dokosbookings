<script setup lang="ts">
import { BBadge } from "@/dokos-ui";
import { formatDuration } from "@/composables/datetime";
import { RouterLink } from "vue-router";
import dayjs from "dayjs";

const props = defineProps<{
	guide: {
		name: string;
		slug: string;
		title: string;
		cover_image?: string;
		summary?: string;
		difficulty?: string;
		estimated_duration?: number;
		author_full_name?: string;
		tags?: string[];
		view_count?: number;
		published_on?: string;
		favorites_count?: number;
		is_favorited?: boolean;
	};
}>();

const difficultyTheme = {
	Beginner: "green",
	Intermediate: "orange",
	Advanced: "red",
} as const;

function formatDate(dateString?: string) {
	if (!dateString) return "";
	return dayjs(dateString).format("DD MMM YYYY");
}
</script>

<template>
	<RouterLink
		:to="{ name: 'CreationGuide', params: { slug: guide.slug } }"
		class="group flex flex-col rounded-xl border border-gray-200 overflow-hidden shadow-sm hover:shadow-md transition-all bg-white hover:-translate-y-0.5 h-full"
	>
		<div class="aspect-[16/9] relative overflow-hidden bg-gradient-to-br from-gray-100 to-gray-200 shrink-0">
			<img
				v-if="guide.cover_image"
				:src="guide.cover_image"
				:alt="guide.title"
				class="w-full h-full object-cover group-hover:scale-105 transition-transform duration-300"
			/>
			<div v-else class="w-full h-full flex items-center justify-center">
				<span class="text-5xl font-bold text-gray-300 select-none">
					{{ guide.title?.[0]?.toUpperCase() ?? "?" }}
				</span>
			</div>
		</div>

		<div class="p-5 flex flex-col flex-1">
			<div class="flex items-start justify-between gap-2 mb-2">
				<h3 class="font-semibold text-gray-900 text-lg leading-tight line-clamp-2 group-hover:text-blue-600 transition-colors">
					{{ guide.title }}
				</h3>
			</div>

			<div v-if="guide.summary" class="text-sm text-gray-600 line-clamp-2 mb-4 flex-1 prose-sm prose-p:my-0 prose-p:leading-relaxed" v-html="guide.summary">
			</div>
			<div v-else class="flex-1"></div>

			<div class="flex flex-wrap items-center gap-2 mb-4">
				<BBadge
					v-if="guide.difficulty"
					:theme="difficultyTheme[guide.difficulty as keyof typeof difficultyTheme] ?? 'gray'"
					variant="soft"
					size="sm"
					class="rounded-full px-2.5"
				>
					{{ guide.difficulty }}
				</BBadge>
				
				<span
					v-for="tag in guide.tags?.slice(0, 2)"
					:key="tag"
					class="text-xs bg-gray-100 text-gray-600 rounded-full px-2.5 py-0.5 border border-gray-200"
				>
					{{ tag }}
				</span>
				<span v-if="(guide.tags?.length || 0) > 2" class="text-xs text-gray-400">
					+{{ (guide.tags?.length || 0) - 2 }}
				</span>
			</div>

			<div class="pt-4 mt-auto border-t border-gray-100 grid grid-cols-2 gap-y-2 text-xs text-gray-500">
				<div v-if="guide.author_full_name" class="flex items-center gap-1.5" title="Author">
					<LucideUser class="w-3.5 h-3.5 shrink-0" />
					<span class="truncate">{{ guide.author_full_name }}</span>
				</div>
				<div v-if="guide.published_on" class="flex items-center gap-1.5" title="Published Date">
					<LucideCalendar class="w-3.5 h-3.5 shrink-0" />
					<span>{{ formatDate(guide.published_on) }}</span>
				</div>
				<div v-if="guide.estimated_duration" class="flex items-center gap-1.5" title="Estimated Duration">
					<LucideClock class="w-3.5 h-3.5 shrink-0" />
					<span>{{ formatDuration(guide.estimated_duration) }}</span>
				</div>
				<div v-if="guide.view_count !== undefined" class="flex items-center gap-1.5" title="Views">
					<LucideEye class="w-3.5 h-3.5 shrink-0" />
					<span>{{ guide.view_count }}</span>
				</div>
				<div
					v-if="guide.favorites_count !== undefined"
					class="flex items-center gap-1.5 z-10 relative transition-colors"
					:title="guide.is_favorited ? 'Favorited' : 'Favorites'"
					:class="guide.is_favorited ? 'text-rose-500' : 'text-gray-500'"
				>
					<LucideHeart
						class="w-3.5 h-3.5 shrink-0"
						:color="guide.is_favorited ? '#f43f5e' : 'none'"
					/>
					<span>{{ guide.favorites_count }}</span>
				</div>
			</div>
		</div>
	</RouterLink>
</template>
