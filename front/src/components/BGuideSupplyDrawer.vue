<script setup lang="ts">
import BGuideSupplyRow from "@/components/BGuideSupplyRow.vue";
import type { Supply } from "@/components/BGuideSupplyRow.vue";
import { Dialog as FDialog } from "frappe-ui";
import { computed, ref } from "vue";

const props = defineProps<{
	supplies: Supply[];
	open: boolean;
}>();

const emit = defineEmits<{
	(e: "close"): void;
	(e: "add"): void;
	(e: "update", idx: number, value: Supply): void;
	(e: "remove", idx: number): void;
}>();

const guideLevelSupplies = computed(() => props.supplies.filter((s) => !s.step));

const byType = computed(() => {
	const groups: Record<string, Supply[]> = { Material: [], Tool: [], Consumable: [] };
	for (const s of props.supplies) {
		(groups[s.supply_type] ??= []).push(s);
	}
	return Object.entries(groups).filter(([, items]) => items.length > 0);
});

const byStep = computed(() => {
	const groups: Record<string, Supply[]> = {};
	for (const s of props.supplies) {
		if (s.step) {
			(groups[s.step] ??= []).push(s);
		}
	}
	return Object.entries(groups);
});

const activeTab = ref<"type" | "step">("type");

const modelValue = computed({
	get: () => props.open,
	set: (val) => {
		if (!val) {
			emit("close");
		}
	},
});
</script>

<template>
	<FDialog
		v-model="modelValue"
		:options="{ title: __('Supplies'), size: '2xl' }"
	>
		<template #body-content>
			<div class="flex items-center border-b border-gray-200 mb-4 pb-2">
				<div class="flex gap-4 text-sm">
					<button
						:class="['font-medium', activeTab === 'type' ? 'text-blue-600 border-b-2 border-blue-600' : 'text-gray-500 hover:text-gray-700']"
						@click="activeTab = 'type'"
					>
						{{ __("By type") }}
					</button>
					<button
						:class="['font-medium', activeTab === 'step' ? 'text-blue-600 border-b-2 border-blue-600' : 'text-gray-500 hover:text-gray-700']"
						@click="activeTab = 'step'"
					>
						{{ __("By step") }}
					</button>
				</div>
			</div>

			<div class="space-y-4">
				<!-- by type -->
				<template v-if="activeTab === 'type'">
					<div v-for="[type, items] in byType" :key="type">
						<h4 class="text-xs font-semibold text-gray-400 uppercase tracking-wide mb-2">{{ __(type) }}</h4>
						<div class="space-y-2">
							<BGuideSupplyRow
								v-for="(s, i) in items"
								:key="s.name ?? i"
								:supply="s"
								:readonly="!!s.step"
								@update="emit('update', supplies.indexOf(s), $event)"
								@remove="emit('remove', supplies.indexOf(s))"
							/>
						</div>
					</div>
					<!-- guide-level add -->
					<button
						type="button"
						class="flex items-center gap-1.5 text-xs text-blue-600 hover:underline mt-4"
						@click="emit('add')"
					>
						<LucidePlus class="w-3 h-3" />
						{{ __("Add guide-level supply") }}
					</button>
				</template>

				<!-- by step -->
				<template v-else>
					<div v-for="[stepName, items] in byStep" :key="stepName">
						<h4 class="text-xs font-semibold text-gray-400 uppercase tracking-wide mb-2">
							{{ __("Step") }}: {{ stepName.slice(0, 8) }}…
						</h4>
						<div class="space-y-2">
							<BGuideSupplyRow
								v-for="(s, i) in items"
								:key="s.name ?? i"
								:supply="s"
								:readonly="true"
							/>
						</div>
					</div>
					<p v-if="byStep.length === 0" class="text-sm text-gray-400">
						{{ __("No step-level supplies yet.") }}
					</p>
				</template>
			</div>
		</template>
	</FDialog>
</template>
