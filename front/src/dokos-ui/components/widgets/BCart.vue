<script setup lang="ts" generic="T extends CartLine">
import BAvatar from "@/dokos-ui/components/chips/BAvatar.vue";
import BButton from "@/dokos-ui/components/buttons/BButton.vue";
import BIcon from "@/dokos-ui/components/chips/BIcon.vue";
import { formatCurrency } from "@/dokos-ui/composables/format";

/**
 * Port of dokos-ui@2.0's BCart onto the vendored pre-2.0 fork. Kept API-identical
 * so the call sites survive the eventual switch to the real package; only the
 * primitives differ — feather icon names instead of lucide mask classes, plain
 * Tailwind greys instead of the ink/outline tokens, and an inline empty state
 * because this fork has no BEmptyList.
 */

type CartLine = {
  name: string;
  item_name: string;
  image?: string;
  qty: number;
  uom?: string;
  amount: number;
};

type CartTotal = {
  label: string;
  value: number;
  variant?: "muted" | "strong";
};

defineProps<{
  items: T[];
  totals?: CartTotal[];
  currency: string;
  removeLabel?: string;
  emptyTitle?: string;
  emptyDescription?: string;
}>();

defineEmits<{ remove: [item: T] }>();

const TOTAL_CLASSES = {
  muted: "text-sm text-gray-600",
  strong: "text-lg font-semibold border-t border-gray-300 pt-2 mt-1",
};
</script>

<template>
  <!-- Grows with its lines and leaves scrolling to whoever mounts it: a scroller here
       as well as in the host panel gives the customer two nested scrollbars, and the
       totals disappear under the inner one. -->
  <div class="BCart flex flex-col">
    <div v-if="!items.length" class="flex flex-col items-center justify-center py-16 gap-4">
      <BIcon name="shopping-cart" size="size-16" class="text-gray-400" />
      <p v-if="emptyTitle" class="text-center text-balance text-2xl font-bold">
        {{ emptyTitle }}
      </p>
      <p v-if="emptyDescription" class="text-center text-balance opacity-70 italic">
        {{ emptyDescription }}
      </p>
      <slot name="empty" />
    </div>

    <template v-else>
      <ul class="divide-y divide-gray-200">
        <li v-for="item in items" :key="item.name" class="flex items-center gap-3 py-3">
          <BAvatar class="shrink-0" :image="item.image" :label="item.item_name" size="lg" />

          <div class="min-w-0 flex-1">
            <p class="truncate">
              {{ item.item_name }}
              <span class="text-gray-600">&times; {{ item.qty }} {{ item.uom }}</span>
            </p>
            <p v-if="$slots['line-meta']" class="truncate text-sm text-gray-600">
              <slot name="line-meta" :item="item" />
            </p>
          </div>

          <span class="shrink-0 text-sm tabular-nums">
            <slot name="line-amount" :item="item">
              {{ formatCurrency(item.amount, currency) }}
            </slot>
          </span>

          <BButton
            class="shrink-0 !rounded-full"
            size="xs"
            theme="red"
            variant="ghost"
            leading-icon="x#thick"
            :aria-label="removeLabel ? `${removeLabel} ${item.item_name}` : item.item_name"
            @click="$emit('remove', item)"
          />
        </li>
      </ul>

      <dl v-if="totals?.length" class="my-4 flex flex-col gap-1">
        <div
          v-for="total in totals"
          :key="total.label"
          class="flex justify-between gap-4"
          :class="total.variant && TOTAL_CLASSES[total.variant]"
        >
          <dt>{{ total.label }}</dt>
          <dd class="tabular-nums">{{ formatCurrency(total.value, currency) }}</dd>
        </div>
      </dl>

      <slot name="actions" />
    </template>
  </div>
</template>
