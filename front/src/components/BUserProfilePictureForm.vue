<script setup lang="ts">
import { session, getSessionUserInfo } from "@/composables/session";
import { BButton, BIcon } from "@/dokos-ui";
import FileUploadHandler from "frappe-ui/src/utils/fileUploadHandler";
import { ref } from "vue";

const userinfo = getSessionUserInfo()

const fileInput = ref(null);
const selectedFile = ref(null);
const previewUrl = ref(null);
const isUploading = ref(false);
const uploadStatus = ref(null);
const currentAvatarUrl = ref("");

const triggerFileInput = () => {
  fileInput.value.click();
};

const handleFileChange = (event) => {
  const file = event.target.files[0];
  if (!file) return;

  uploadStatus.value = null;
  selectedFile.value = file;
  previewUrl.value = URL.createObjectURL(file);
};

const cancelSelection = () => {
  selectedFile.value = null;
  previewUrl.value = null;
  if (fileInput.value) fileInput.value.value = ""; // value of input ref
};

// 3. Mock Upload Function
const uploadImage = async () => {
  if (!selectedFile.value) return;

  isUploading.value = true;
  uploadStatus.value = null;

  try {
    await doUpload(selectedFile.value);

    currentAvatarUrl.value = previewUrl.value; // Set the preview as the new "permanent" image
    uploadStatus.value = "success";
    selectedFile.value = null;
    setTimeout(() => {
      uploadStatus.value = null; // Clear success message
    }, 5000);
  } catch (error) {
    console.error(error);
    uploadStatus.value = "error";
  } finally {
    isUploading.value = false;
  }
};

async function doUpload(file: File) {
  const uploader = new FileUploadHandler();
  await uploader.upload(file, {
    private: false,
    doctype: "User",
    docname: session.user,
    fieldname: "user_image",
    upload_endpoint: "/api/method/bookings.ui.api_handlers.file.upload_profile_picture",
  });
  getSessionUserInfo();
}
</script>

<template>
  <div class="flex flex-wrap items-center justify-center pb-8 gap-4">
    <div class="relative group">
      <div
        class="w-32 h-32 rounded-full overflow-hidden border-4 border-gray-200 shadow-sm relative"
      >
        <img
          :src="previewUrl || currentAvatarUrl || userinfo.data?.user?.image"
          :alt="__('Profile picture')"
          class="w-full h-full object-cover"
        />

        <div
          v-if="isUploading"
          class="absolute inset-0 bg-black/50 flex items-center justify-center"
        >
          <BIcon name="loader" class="motion-safe:animate-spin size-8 text-white" />
        </div>
      </div>

      <div
        v-if="!selectedFile"
        class="absolute right-0 bottom-0 size-12 p-3 rounded-full bg-primary text-white group-hover:scale-110 group-focus-within:scale-110 transition-transform"
      >
        <BIcon name="edit-3" class="ml-0.5" />
      </div>

      <button
        @click="triggerFileInput"
        type="button"
        :disabled="isUploading"
        class="absolute inset-0 flex items-center justify-center w-full h-full"
        title=""
      >
        <span class="sr-only"> {{ __("Change my profile picture") }} </span>
      </button>
    </div>

    <input
      type="file"
      ref="fileInput"
      class="hidden"
      accept="image/*"
      @change="handleFileChange"
    />

    <div class="space-y-3 mr-auto">
      <h2 class="text-xl font-semibold text-gray-800 mb-4">
        {{ __("Add or change my profile picture") }}
      </h2>

      <p v-if="!selectedFile && !uploadStatus" class="text-sm opacity-70">
        {{ __("Allowed file formats: *.jpeg, *.jpg, *.png") }}
      </p>

      <div v-if="selectedFile" class="space-x-2">
        <BButton
          @click="uploadImage"
          :disabled="isUploading"
          :loading="isUploading"
          trailing-icon="check"
          theme="primary"
          size="lg"
        >
          {{ __("Update") }}
        </BButton>

        <BButton
          @click="cancelSelection"
          :disabled="isUploading"
          theme="gray"
          variant="soft"
          size="lg"
          trailing-icon="x"
        >
          {{ __("Cancel") }}
        </BButton>
      </div>

      <div
        v-if="uploadStatus === 'success'"
        class="p-3 bg-green-50 text-green-700 text-sm rounded-md text-center"
      >
        {{ __("Profile picture updated successfully!") }}
      </div>
      <div
        v-if="uploadStatus === 'error'"
        class="p-3 bg-red-50 text-red-700 text-sm rounded-md text-center"
      >
        {{ __("An error occurred while updating the profile picture. Please try again.") }}
      </div>
    </div>
  </div>
</template>
