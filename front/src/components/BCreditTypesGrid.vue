<script setup lang="ts">
import BLayoutBasicGrid from "@/components/BLayoutBasicGrid.vue";

import BRichCard from "@/components/BRichCard.vue";
import BRichCardBadge from "@/components/BRichCardBadge.vue";
import { useCreditTypesRes } from "@/composables/credits";
import { formatDuration } from "@/composables/datetime";
import { computed } from "vue";
import BButton from "./BButton.vue";

const props = defineProps<{
  limit?: number
}>()

const res = useCreditTypesRes()

const creditTypes = computed(() => (res.data ? Object.values(res.data) : []));
const creditTypesLimited = computed(() => {
  if (props.limit) {
    return creditTypes.value.slice(0, props.limit)
  } else {
    return creditTypes.value
  }
})
</script>

<template>
  <BLayoutBasicGrid>
    <template v-for="creditType in creditTypesLimited">
      <BRichCard :title="creditType.label" :href="'/' + creditType.route">
        <template #badges>
          <BRichCardBadge v-if="creditType.formatted_price">
            {{ creditType.formatted_price }}
          </BRichCardBadge>
        </template>
        <p class="px-2 pb-2 text-sm" v-if="creditType.validity">
          Valide pendant {{ formatDuration(creditType.validity * 1000) }}
        </p>
      </BRichCard>
    </template>

    <BButton v-if="creditTypes.length > props.limit" class="place-self-center" theme="primary" trailing-icon="arrow-right">
      Voir tous les crédits
    </BButton>
  </BLayoutBasicGrid>
</template>
