<script setup lang="ts">
import BCreationGuideCard from "@/components/BCreationGuideCard.vue";
import { useCachedResource } from "@/composables/resource";
import { isGuest, getSessionUserInfo } from "@/composables/session";
import { BBadge, BHeader, BLayout, BLayoutPage } from "@/dokos-ui";
import { createResource } from "frappe-ui";
import { computed, ref, watch } from "vue";
import { useRouter, useRoute } from "vue-router";

const router = useRouter();
const route = useRoute();
const userInfo = getSessionUserInfo();

const search = ref("");
const selectedDifficulty = ref<string[]>([]);
const favoritesOnly = ref(false);
const sort = ref<"recent" | "popular" | "alpha" | "favorites">("recent");
const resourceFilter = ref((route.query.resource as string) || "");
const offset = ref(0);
const LIMIT = 20;

const guides = ref<any[]>([]);
const total = ref(0);
const loading = ref(false);

const difficulties = ["Beginner", "Intermediate", "Advanced"];

const fetchResource = createResource({
	url: "bookings.ui.api.list_creation_guides",
	auto: false,
	onSuccess(data: any) {
		if (offset.value === 0) {
			guides.value = data.items ?? [];
		} else {
			guides.value.push(...(data.items ?? []));
		}
		total.value = data.total ?? 0;
		loading.value = false;
	},
	onError() {
		loading.value = false;
	},
});

const searchResource = createResource({
	url: "bookings.ui.api.search_creation_guides",
	auto: false,
	onSuccess(data: any) {
		guides.value = data.items ?? [];
		total.value = data.total ?? 0;
		loading.value = false;
	},
	onError() {
		loading.value = false;
	},
});

function doFetch(resetOffset = false): void {
	if (resetOffset) offset.value = 0;
	loading.value = true;
	if (search.value.trim().length >= 2) {
		searchResource.fetch({
			query: search.value.trim(),
			limit: LIMIT,
			resource: resourceFilter.value || undefined,
		});
	} else {
		fetchResource.fetch({
			difficulty: JSON.stringify(selectedDifficulty.value),
			sort: sort.value,
			limit: LIMIT,
			offset: offset.value,
			favorites_only: favoritesOnly.value ? "true" : "false",
			resource: resourceFilter.value || undefined,
		});
	}
}

doFetch(true);

watch([sort, selectedDifficulty, favoritesOnly], () => doFetch(true));

let searchTimer: ReturnType<typeof setTimeout> | null = null;
watch(search, () => {
	if (searchTimer) clearTimeout(searchTimer);
	searchTimer = setTimeout(() => doFetch(true), 350);
});

function loadMore(): void {
	offset.value += LIMIT;
	doFetch(false);
}

function toggleDifficulty(d: string): void {
	const idx = selectedDifficulty.value.indexOf(d);
	if (idx >= 0) {
		selectedDifficulty.value.splice(idx, 1);
	} else {
		selectedDifficulty.value.push(d);
	}
}
</script>

<template>
	<BLayout>
		<BLayoutPage>
			<BHeader :title="__('Creation Guides')" />

			<!-- filters bar -->
			<div class="flex flex-col gap-3 md:flex-row md:items-center mb-6">
				<div class="relative flex-1">
					<LucideSearch class="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-gray-400" />
					<input
						v-model="search"
						type="search"
						:placeholder="__('Search guides…')"
						class="w-full pl-9 pr-4 py-2 border border-gray-200 rounded-lg text-sm focus:outline-none focus:ring-1 focus:ring-blue-400"
					/>
				</div>

				<div class="flex items-center gap-2 flex-wrap">
					<button
						v-for="d in difficulties"
						:key="d"
						type="button"
						:class="[
							'text-xs px-3 py-1.5 rounded-full border transition-colors',
							selectedDifficulty.includes(d)
								? 'bg-blue-600 text-white border-blue-600'
								: 'border-gray-200 text-gray-600 hover:border-blue-400',
						]"
						@click="toggleDifficulty(d)"
					>
						{{ d }}
					</button>

					<select
						v-model="sort"
						class="text-xs border border-gray-200 rounded px-2 py-1.5 focus:outline-none focus:ring-1 focus:ring-blue-400"
					>
						<option value="recent">{{ __("Most recent") }}</option>
						<option value="popular">{{ __("Most viewed") }}</option>
						<option value="favorites">{{ __("Most favorited") }}</option>
						<option value="alpha">{{ __("Alphabetical") }}</option>
					</select>

					<button
						v-if="!isGuest()"
						type="button"
						:class="[
							'text-xs px-3 py-1.5 rounded-full border transition-colors flex items-center gap-1',
							favoritesOnly
								? 'bg-rose-50 text-rose-600 border-rose-200'
								: 'border-gray-200 text-gray-600 hover:border-rose-300 hover:text-rose-500',
						]"
						@click="favoritesOnly = !favoritesOnly"
					>
						<LucideHeart class="w-3.5 h-3.5" :class="{ 'fill-current': favoritesOnly }" />
						{{ __("My Favorites") }}
					</button>

					<button
						v-if="!isGuest()"
						type="button"
						class="flex items-center gap-1.5 text-xs bg-blue-600 text-white px-3 py-1.5 rounded-lg hover:bg-blue-700 transition-colors"
						@click="router.push({ name: 'NewCreationGuide' })"
					>
						<LucidePlus class="w-3.5 h-3.5" />
						{{ __("New guide") }}
					</button>
				</div>
			</div>

			<!-- active filters chips -->
			<div v-if="selectedDifficulty.length || resourceFilter" class="flex flex-wrap gap-2 mb-4">
				<button
					v-if="resourceFilter"
					type="button"
					class="flex items-center gap-1 text-xs bg-purple-50 text-purple-700 rounded-full px-2.5 py-1 hover:bg-purple-100"
					@click="resourceFilter = ''; doFetch(true)"
				>
					{{ __("Resource:") }} {{ resourceFilter }}
					<LucideX class="w-3 h-3" />
				</button>
				<button
					v-for="d in selectedDifficulty"
					:key="d"
					type="button"
					class="flex items-center gap-1 text-xs bg-blue-50 text-blue-700 rounded-full px-2.5 py-1 hover:bg-blue-100"
					@click="toggleDifficulty(d)"
				>
					{{ d }}
					<LucideX class="w-3 h-3" />
				</button>
				<button
					type="button"
					class="text-xs text-gray-400 hover:text-gray-600 underline"
					@click="selectedDifficulty = []"
				>
					{{ __("Clear all") }}
				</button>
			</div>

			<!-- grid -->
			<div v-if="guides.length" class="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-3 gap-5">
				<BCreationGuideCard v-for="guide in guides" :key="guide.name" :guide="guide" />
			</div>

			<div v-else-if="!loading" class="text-center py-16 text-gray-400">
				<LucideBookOpen class="w-10 h-10 mx-auto mb-3 opacity-40" />
				<p>{{ __("No guides found.") }}</p>
			</div>

			<div v-if="loading" class="flex justify-center py-8">
				<div class="animate-spin rounded-full h-8 w-8 border-b-2 border-blue-600" />
			</div>

			<div v-if="!loading && guides.length < total" class="flex justify-center mt-6">
				<button
					type="button"
					class="text-sm text-blue-600 hover:underline"
					@click="loadMore"
				>
					{{ __("Load more") }}
				</button>
			</div>
		</BLayoutPage>
	</BLayout>
</template>
