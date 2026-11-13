<script setup lang="ts">
import { BButton } from "@/dokos-ui";
import { FileUploader } from "frappe-ui";
import { watch, reactive } from "vue";

const emits = defineEmits(["file-success"]);

const file = reactive({
  file_url: "",
  name: ""
});

watch(file, () => {
	if (!file.file_url) {
		file.name = "";
	} else {
		emits("file-success", file);
	}
});
</script>

<template>
	<FileUploader @success="(v) => {
		Object.assign(file, {
			file_url: v.file_url,
			name: v.name
		})
	}" :upload-args="{
		private: true,
		upload_endpoint: '/api/method/bookings.ui.api.upload_file',
	}">
		<template #default="{ file, uploading, progress, uploaded, message, error, total, success, openFileSelector }">
			<BButton @click="openFileSelector" :loading="uploading" variant="soft" theme="orange">
				{{ uploading ? __('Uploading {0}%', [progress]) : __('Upload a document') }}
			</BButton>
		</template>
	</FileUploader>
</template>
