<script setup lang="ts">
import BGuideSupplyRow from "@/components/BGuideSupplyRow.vue";
import type { Supply } from "@/components/BGuideSupplyRow.vue";
import { computed, ref } from "vue";

const props = defineProps<{ supplies: Supply[] }>();

const open = ref(props.supplies.length <= 10);

const byType = computed(() => {
	const groups: Record<string, Supply[]> = { Material: [], Tool: [], Consumable: [] };
	for (const s of props.supplies) {
		(groups[s.supply_type] ??= []).push(s);
	}
	return Object.entries(groups).filter(([, items]) => items.length > 0);
});

function copyList(): void {
	const lines: string[] = [`${__("What you'll need")}\n`];
	for (const [type, items] of byType.value) {
		lines.push(type.toUpperCase());
		for (const s of items) {
			const qty = s.quantity ? ` ${s.quantity}${s.unit ? " " + s.unit : ""}` : "";
			const opt = s.optional ? ` (${__("optional")})` : "";
			lines.push(`- ${s.item_name}:${qty}${opt}`);
		}
		lines.push("");
	}
	navigator.clipboard.writeText(lines.join("\n"));
}
</script>

<template>
	<div class="border border-gray-200 rounded-lg overflow-hidden">
		<button
			type="button"
			class="w-full flex items-center justify-between px-4 py-3 bg-gray-50 hover:bg-gray-100 transition-colors"
			@click="open = !open"
		>
			<span class="font-medium text-sm flex items-center gap-2">
				<LucidePackage class="w-4 h-4 text-gray-500" />
				{{ __("What you'll need") }}
				<span class="text-gray-400 font-normal">({{ supplies.length }})</span>
			</span>
			<div class="flex items-center gap-2">
				<button
					v-if="open"
					type="button"
					class="text-xs text-blue-600 hover:underline"
					@click.stop="copyList"
				>
					{{ __("Copy list") }}
				</button>
				<LucideChevronDown
					:class="['w-4 h-4 text-gray-400 transition-transform', open ? 'rotate-180' : '']"
				/>
			</div>
		</button>

		<div v-if="open" class="px-4 py-3 space-y-4">
			<div v-for="[type, items] in byType" :key="type">
				<h4 class="text-xs font-semibold text-gray-500 uppercase tracking-wide mb-2">{{ __(type) }}</h4>
				<div class="space-y-0.5">
					<BGuideSupplyRow
						v-for="supply in items"
						:key="supply.name ?? supply.item_name"
						:supply="supply"
						:readonly="true"
					/>
				</div>
			</div>
		</div>
	</div>
</template>
