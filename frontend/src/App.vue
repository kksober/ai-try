<template>
  <div class="page">
    <header class="hero">
      <div class="hero-text">
        <div class="eyebrow">AI Try-On Studio</div>
        <h1 class="title">模特换装生成器</h1>
        <p class="subtitle">用一张人物图 + 一张衣服图，生成高质量穿搭写真。</p>
        <div class="hero-actions">
          <el-button type="primary" @click="scrollToForm">开始创作</el-button>
          <el-button @click="generate" :disabled="!personId || !clothId">一键生成</el-button>
        </div>
      </div>
      <div class="hero-card">
        <div class="hero-badge">Design-grade</div>
        <div class="hero-preview" v-if="resultUrl">
          <img :src="resultUrl" alt="result" />
        </div>
        <div class="hero-placeholder" v-else>
          预览图将在这里出现
        </div>
      </div>
    </header>

    <main class="grid" ref="formRef">
      <section class="panel">
        <div class="panel-header">
          <h2>上传区</h2>
          <span class="panel-note">支持 jpg/png/webp</span>
        </div>
        <div class="upload-row">
          <div class="upload-card">
            <div class="upload-title">人物图</div>
            <el-upload action="" :http-request="uploadPerson" :show-file-list="false" accept="image/*">
              <el-button type="primary">上传人物图</el-button>
            </el-upload>
            <div v-if="personPreview" class="preview">
              <img :src="personPreview" alt="person preview" />
            </div>
          </div>
          <div class="upload-card">
            <div class="upload-title">衣服图</div>
            <el-upload action="" :http-request="uploadCloth" :show-file-list="false" accept="image/*">
              <el-button type="success">上传衣服图</el-button>
            </el-upload>
            <div v-if="clothPreview" class="preview">
              <img :src="clothPreview" alt="cloth preview" />
            </div>
          </div>
        </div>
      </section>

      <section class="panel">
        <div class="panel-header">
          <h2>参数区</h2>
          <span class="panel-note">风格与比例可自由搭配</span>
        </div>
        <div class="field">
          <label>风格</label>
          <el-select v-model="style" placeholder="选择风格" style="width:100%;">
            <el-option label="日常" value="日常" />
            <el-option label="通勤" value="通勤" />
            <el-option label="时尚" value="时尚" />
            <el-option label="国风" value="国风" />
            <el-option label="韩系" value="韩系" />
          </el-select>
        </div>
        <div class="field">
          <label>关键词</label>
          <el-input v-model="styleKeywords" placeholder="干净、柔光、质感" />
        </div>
        <div class="field">
          <label>模型提供方</label>
          <el-select v-model="modelProvider" placeholder="选择模型" style="width:100%;">
            <el-option label="Z-Image Turbo (文本生图)" value="zimage" />
            <el-option label="通义万相 Qwen Image Edit (图生图)" value="dashscope_qwen_edit" />
            <el-option label="腾讯混元 图生图 (单图风格化)" value="tencent_image_to_image" />
          </el-select>
        </div>
        <div class="field">
          <label>模型名称(可选)</label>
          <el-input v-model="modelName" placeholder="例如 qwen-image-edit-max" />
        </div>
        <div class="field">
          <label>补充描述</label>
          <el-input v-model="extraNotes" type="textarea" :rows="3" placeholder="人物气质、身高比例、衣服细节" />
        </div>
        <div class="field">
          <label>图片比例</label>
          <el-radio-group v-model="ratio">
            <el-radio label="1:1">1:1</el-radio>
            <el-radio label="4:3">4:3</el-radio>
            <el-radio label="16:9">16:9</el-radio>
          </el-radio-group>
        </div>
        <el-button type="primary" class="cta" @click="generate">生成穿搭图</el-button>
      </section>

      <section class="panel">
        <div class="panel-header">
          <h2>结果区</h2>
          <span class="panel-note">可下载高清 PNG</span>
        </div>
        <div v-if="loading" class="loading">生成中，请稍候...</div>
        <div v-if="resultUrl" class="result-box">
          <img :src="resultUrl" alt="result" />
          <div class="actions">
            <el-button type="success" @click="download">一键下载</el-button>
            <el-button @click="generate">重新生成</el-button>
          </div>
        </div>
        <div v-if="prompt" class="prompt">Prompt: {{ prompt }}</div>
      </section>

      <section class="panel">
        <div class="panel-header">
          <h2>历史区</h2>
          <span class="panel-note">最近 30 条</span>
        </div>
        <div class="history">
          <div v-for="item in history" :key="item.id" class="history-item">
            <img :src="item.image_url" alt="history" />
            <div class="history-meta">
              <div>{{ item.style }} / {{ item.ratio }}</div>
              <el-button type="danger" size="small" @click="deleteHistory(item.id)">删除</el-button>
            </div>
          </div>
        </div>
      </section>
    </main>
  </div>
</template>

<script setup>
import { ref } from "vue";
import { ElMessage } from "element-plus";
import api from "./api/client";

const formRef = ref(null);
const personId = ref("");
const clothId = ref("");
const style = ref("日常");
const styleKeywords = ref("");
const ratio = ref("1:1");
const extraNotes = ref("");
const modelProvider = ref("zimage");
const modelName = ref("");
const resultUrl = ref("");
const prompt = ref("");
const loading = ref(false);
const history = ref([]);
const personPreview = ref("");
const clothPreview = ref("");

function scrollToForm() {
  if (formRef.value) {
    formRef.value.scrollIntoView({ behavior: "smooth" });
  }
}

async function uploadPerson(options) {
  const { file, onSuccess, onError } = options;
  try {
    if (personPreview.value) URL.revokeObjectURL(personPreview.value);
    personPreview.value = URL.createObjectURL(file);
    const form = new FormData();
    form.append("file", file);
    const res = await api.post("/api/upload/person", form);
    personId.value = res.data.person_id;
    ElMessage.success("人物图上传成功");
    onSuccess && onSuccess(res.data);
  } catch (e) {
    ElMessage.error("人物图上传失败");
    onError && onError(e);
  }
}

async function uploadCloth(options) {
  const { file, onSuccess, onError } = options;
  try {
    if (clothPreview.value) URL.revokeObjectURL(clothPreview.value);
    clothPreview.value = URL.createObjectURL(file);
    const form = new FormData();
    form.append("file", file);
    const res = await api.post("/api/upload/cloth", form);
    clothId.value = res.data.cloth_id;
    ElMessage.success("衣服图上传成功");
    onSuccess && onSuccess(res.data);
  } catch (e) {
    ElMessage.error("衣服图上传失败");
    onError && onError(e);
  }
}

async function generate() {
  if (!personId.value || !clothId.value) return ElMessage.warning("请先上传人物图和衣服图");
  loading.value = true;
  try {
    const res = await api.post("/api/generate", {
      person_id: personId.value,
      cloth_id: clothId.value,
      style: style.value,
      style_keywords: styleKeywords.value,
      ratio: ratio.value,
      extra_notes: extraNotes.value,
      model_provider: modelProvider.value,
      model_name: modelName.value || null,
    });
    resultUrl.value = "http://localhost:8000" + res.data.image_url;
    prompt.value = res.data.prompt;
    await loadHistory();
  } catch (e) {
    ElMessage.error("生成失败，请重试");
  } finally {
    loading.value = false;
  }
}

async function loadHistory() {
  const res = await api.get("/api/history");
  history.value = res.data.items.map((i) => ({
    ...i,
    image_url: "http://localhost:8000" + i.image_url,
  }));
}

async function deleteHistory(id) {
  await api.delete(`/api/history/${id}`);
  await loadHistory();
}

function download() {
  const link = document.createElement("a");
  link.href = resultUrl.value;
  link.download = "outfit.png";
  link.click();
}

loadHistory();
</script>
