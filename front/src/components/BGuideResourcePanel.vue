<script setup lang="ts">
import { RouterLink } from "vue-router";

export interface GuideResource {
	resource: string;
	label?: string;
	route?: string;
	notes?: string;
}

defineProps<{ resources: GuideResource[] }>();
</script>

<template>
	<div v-if="resources.length" class="border border-gray-200 rounded-lg overflow-hidden">
		<div class="px-4 py-3 bg-gray-50 border-b border-gray-200">
			<h3 class="font-medium text-sm flex items-center gap-2">
				<LucideWrench class="w-4 h-4 text-gray-500" />
				{{ __("Resources needed") }}
			</h3>
		</div>
		<div class="divide-y divide-gray-100">
			<div
				v-for="res in resources"
				:key="res.resource"
				class="flex items-center justify-between px-4 py-3"
			>
				<div>
					<span class="text-sm font-medium">{{ res.label || res.resource }}</span>
					<p v-if="res.notes" class="text-xs text-gray-500 mt-0.5">{{ res.notes }}</p>
				</div>
				<RouterLink
					v-if="res.route"
					:to="{ name: 'Resource', params: { resourceId: res.route } }"
					class="text-xs text-blue-600 hover:underline whitespace-nowrap ml-4"
				>
					{{ __("Book now") }} →
				</RouterLink>
			</div>
		</div>
	</div>
</template>
