<script setup lang="ts">
import { Avatar as FAvatar, FeatherIcon } from "frappe-ui";
import { BBadge } from "@/dokos-ui";
import { required_badge_t } from "@/types";

defineProps<{
  badge: required_badge_t;
  owned?: boolean;
}>();
</script>

<template>
  <div
    class="rounded-lg border p-3 flex items-center gap-3"
    :class="owned ? 'border-green-500/40 bg-green-50/40' : 'border-orange-500/40 bg-orange-50/40'"
  >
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
</template>
