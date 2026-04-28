<script setup lang="ts">
import { Avatar as FAvatar, FeatherIcon } from "frappe-ui";
import { BBadge, BButton } from "@/dokos-ui";
import { required_badge_t } from "@/types";
import { computed } from "vue";

const props = defineProps<{
  badge: required_badge_t;
  owned?: boolean;
}>();

const lmsCourse = computed(() => props.badge.grant_routes?.lms_course || null);
const upcomingEvents = computed(() => props.badge.grant_routes?.upcoming_events || []);

function formatDate(iso: string): string {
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
    class="rounded-lg border p-3 flex flex-col gap-2"
    :class="owned ? 'border-green-500/40 bg-green-50/40' : 'border-orange-500/40 bg-orange-50/40'"
  >
    <div class="flex items-center gap-2">
      <FAvatar shape="square" size="2xl" :image="badge.image" :label="badge.name" />
      <div class="flex-1 font-medium">{{ badge.name }}</div>
      <BBadge v-if="owned" theme="green" variant="subtle" size="md">
        <FeatherIcon name="check-circle" class="!size-3 mr-1" />
        Acquis
      </BBadge>
      <BBadge v-else theme="orange" variant="subtle" size="md">
        <FeatherIcon name="lock" class="!size-3 mr-1" />
        Requis
      </BBadge>
    </div>

    <div v-if="!owned" class="flex flex-col gap-2 pt-1">
      <div class="text-xs text-gray-600">Comment l'obtenir :</div>

      <BButton
        v-if="lmsCourse"
        :href="lmsCourse.url"
        target="_blank"
        theme="blue"
        variant="subtle"
        size="sm"
        leading-icon="book-open"
      >
        Suivre la formation : {{ lmsCourse.title }}
      </BButton>

      <div v-if="upcomingEvents.length" class="flex flex-col gap-1">
        <div class="text-xs text-gray-500">Prochaines sessions :</div>
        <BButton
          v-for="ev in upcomingEvents"
          :key="ev.name"
          :href="`/${ev.route}`"
          target="_blank"
          theme="blue"
          variant="subtle"
          size="sm"
          leading-icon="calendar"
        >
          {{ ev.subject }} — {{ formatDate(ev.starts_on) }}
        </BButton>
      </div>

      <div
        v-if="!lmsCourse && !upcomingEvents.length"
        class="text-sm text-orange-700"
      >
        Aucun parcours d'obtention configuré pour ce badge. Contactez un administrateur.
      </div>
    </div>
  </div>
</template>
