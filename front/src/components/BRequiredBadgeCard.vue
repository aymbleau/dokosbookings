<script setup lang="ts">
import { Avatar as FAvatar, FeatherIcon, Dialog as FDialog } from "frappe-ui";
import { BBadge, BButton, BRichCard } from "@/dokos-ui";
import { required_badge_t } from "@/types";
import { computed, ref } from "vue";

const props = defineProps<{
  badge: required_badge_t;
  owned?: boolean;
}>();

const showRoutes = ref(false);

const lmsCourse = computed(() => props.badge.grant_routes?.lms_course || null);
const upcomingEvents = computed(() => props.badge.grant_routes?.upcoming_events || []);
const hasRoute = computed(() => !!lmsCourse.value || upcomingEvents.value.length > 0);

function formatDateTime(iso: string): string {
  try {
    return new Date(iso).toLocaleString(undefined, {
      dateStyle: "medium",
      timeStyle: "short",
    });
  } catch {
    return iso;
  }
}
</script>

<template>
  <div
    class="rounded-lg border p-3 flex flex-col gap-3"
    :class="owned ? 'border-green-500/40 bg-green-50/40' : 'border-orange-500/40 bg-orange-50/40'"
  >
    <div class="flex items-center gap-3 min-w-0">
      <FAvatar shape="square" size="2xl" :image="badge.image" :label="badge.name" />
      <div class="flex-1 min-w-0 font-medium truncate">{{ badge.name }}</div>
      <BBadge v-if="owned" theme="green" variant="subtle" size="md">
        <FeatherIcon name="check-circle" class="!size-3 mr-1" />
        Acquis
      </BBadge>
      <BBadge v-else theme="orange" variant="subtle" size="md">
        <FeatherIcon name="lock" class="!size-3 mr-1" />
        Requis
      </BBadge>
    </div>

    <BButton
      v-if="!owned"
      theme="blue"
      variant="soft"
      size="sm"
      leading-icon="info"
      class="self-start"
      @click="showRoutes = true"
    >
      Comment l'obtenir
    </BButton>
  </div>

  <FDialog v-model="showRoutes" :options="{ title: `Comment obtenir le badge « ${badge.name} »` }">
    <template #body-content>
      <div v-if="!hasRoute" class="text-sm text-orange-700">
        Aucun parcours d'obtention configuré pour ce badge. Contactez un administrateur.
      </div>
      <div v-else class="flex flex-col gap-3">
        <BRichCard
          v-if="lmsCourse"
          :title="lmsCourse.title"
          :href="lmsCourse.url"
          :hide-top="true"
          :compact="true"
        >
          <template #subtitle>
            <FeatherIcon name="book-open" class="!size-3 mr-1 inline" />
            Suivre la formation en ligne
          </template>
        </BRichCard>

        <template v-if="upcomingEvents.length">
          <div v-if="lmsCourse" class="text-xs text-gray-500 mt-2">
            Ou rejoignez l'une des prochaines sessions :
          </div>
          <div v-else class="text-xs text-gray-500">Prochaines sessions :</div>
          <BRichCard
            v-for="ev in upcomingEvents"
            :key="ev.name"
            :title="ev.subject"
            :to="{ name: 'Event', params: { id: ev.name } }"
            :hide-top="true"
            :compact="true"
          >
            <template #subtitle>
              <FeatherIcon name="calendar" class="!size-3 mr-1 inline" />
              {{ formatDateTime(ev.starts_on) }}
            </template>
          </BRichCard>
        </template>
      </div>
    </template>
  </FDialog>
</template>
