#pragma once

#include <cuda_fp16.h>
#include <cuda_runtime.h>

#include <algorithm>
#include <cmath>
#include <cstddef>
#include <cstdint>
#include <cstdlib>
#include <limits>
#include <stdexcept>
#include <string>
#include <vector>

namespace stg::kesco::transformer_decode {

inline constexpr int kLayerCount = 40;
inline constexpr int kHeadDimension = 128;
inline constexpr int kTasksPerLayer = 14;
inline constexpr int kVocabularyProjectionTask = kLayerCount * kTasksPerLayer;
inline constexpr int kArgmaxTask = kVocabularyProjectionTask + 1;
inline constexpr int kTaskCount = kArgmaxTask + 1;

struct Config {
  int hidden = 5120;
  int feed_forward = 13824;
  int context = 2048;
  int vocabulary = 32000;
  int heads = 40;
};

struct Layer {
  __half* query_weights = nullptr;
  __half* key_weights = nullptr;
  __half* value_weights = nullptr;
  __half* output_weights = nullptr;
  __half* gate_weights = nullptr;
  __half* up_weights = nullptr;
  __half* down_weights = nullptr;
  __half* key_cache = nullptr;
  __half* value_cache = nullptr;
  float* query = nullptr;
  float* context = nullptr;
  float* attention_output = nullptr;
  float* attention_norm = nullptr;
  float* gate = nullptr;
  float* up = nullptr;
  float* swiglu = nullptr;
  float* mlp_output = nullptr;
  float* output = nullptr;
  float* scores = nullptr;
  float* probabilities = nullptr;
};

struct Workspace {
  Config config;
  std::vector<void*> allocations;
  std::vector<Layer> layers;
  __half* parameters = nullptr;
  __half* vocabulary_weights = nullptr;
  __half* key_value_cache = nullptr;
  float* activations = nullptr;
  float* input = nullptr;
  float* logits = nullptr;
  int* next_token = nullptr;
};

inline void check_cuda(cudaError_t status, const char* operation) {
  if (status != cudaSuccess) {
    throw std::runtime_error(
        std::string(operation) + ": " + cudaGetErrorString(status));
  }
}

inline int configured_integer(const char* name, int fallback) {
  const char* value = std::getenv(name);
  if (value == nullptr || *value == '\0') return fallback;
  try {
    std::size_t parsed = 0;
    const int result = std::stoi(value, &parsed);
    if (parsed != std::string(value).size()) {
      throw std::invalid_argument("trailing characters");
    }
    return result;
  } catch (const std::exception&) {
    throw std::invalid_argument(std::string(name) + " must be an integer");
  }
}

inline Config read_config() {
  Config config;
  config.hidden = configured_integer("STG_TRANSFORMER_HIDDEN", config.hidden);
  config.feed_forward =
      configured_integer("STG_TRANSFORMER_FFN", config.feed_forward);
  config.context =
      configured_integer("STG_TRANSFORMER_CONTEXT", config.context);
  config.vocabulary =
      configured_integer("STG_TRANSFORMER_VOCAB", config.vocabulary);

  if (config.hidden < kHeadDimension ||
      config.hidden % kHeadDimension != 0) {
    throw std::invalid_argument(
        "STG_TRANSFORMER_HIDDEN must be a positive multiple of 128");
  }
  if (config.feed_forward <= 0 || config.context <= 0 ||
      config.vocabulary <= 1) {
    throw std::invalid_argument(
        "Transformer FFN, context, and vocabulary sizes must be positive");
  }
  if (config.hidden > 8192 || config.feed_forward > 32768 ||
      config.context > 8192 || config.vocabulary > 131072) {
    throw std::invalid_argument(
        "Transformer dimensions exceed the supported safety limits");
  }
  config.heads = config.hidden / kHeadDimension;
  return config;
}

template <typename T>
inline T* allocate(Workspace& workspace, std::size_t count) {
  if (count == 0 || count > std::numeric_limits<std::size_t>::max() / sizeof(T)) {
    throw std::invalid_argument("invalid Transformer workspace allocation size");
  }
  T* pointer = nullptr;
  check_cuda(cudaMalloc(reinterpret_cast<void**>(&pointer), count * sizeof(T)),
             "cudaMalloc Transformer workspace");
  workspace.allocations.push_back(pointer);
  return pointer;
}

__global__ void initialize_half_array(__half* values,
                                      std::size_t count,
                                      std::uint32_t seed,
                                      float amplitude) {
  for (std::size_t index =
           static_cast<std::size_t>(blockIdx.x) * blockDim.x + threadIdx.x;
       index < count;
       index += static_cast<std::size_t>(blockDim.x) * gridDim.x) {
    std::uint32_t value = static_cast<std::uint32_t>(index) ^
        (static_cast<std::uint32_t>(index >> 32) * 0x9e3779b9u) ^ seed;
    value ^= value >> 16;
    value *= 0x7feb352du;
    value ^= value >> 15;
    value *= 0x846ca68bu;
    value ^= value >> 16;
    const float unit =
        static_cast<float>(value & 0xffffu) / 32767.5f - 1.0f;
    values[index] = __float2half(unit * amplitude);
  }
}

__global__ void initialize_float_array(float* values,
                                       std::size_t count) {
  for (std::size_t index =
           static_cast<std::size_t>(blockIdx.x) * blockDim.x + threadIdx.x;
       index < count;
       index += static_cast<std::size_t>(blockDim.x) * gridDim.x) {
    values[index] =
        (static_cast<int>(index % 97u) - 48) * 0.01f;
  }
}

inline std::size_t parameter_count(const Config& config) {
  const std::size_t hidden = static_cast<std::size_t>(config.hidden);
  const std::size_t feed_forward =
      static_cast<std::size_t>(config.feed_forward);
  const std::size_t per_layer =
      4 * hidden * hidden + 3 * hidden * feed_forward;
  return static_cast<std::size_t>(kLayerCount) * per_layer +
      static_cast<std::size_t>(config.vocabulary) * hidden;
}

inline std::size_t key_value_element_count(const Config& config) {
  return static_cast<std::size_t>(kLayerCount) * 2 *
      static_cast<std::size_t>(config.context) *
      static_cast<std::size_t>(config.hidden);
}

inline std::size_t activation_count(const Config& config) {
  const std::size_t hidden = static_cast<std::size_t>(config.hidden);
  const std::size_t feed_forward =
      static_cast<std::size_t>(config.feed_forward);
  const std::size_t attention =
      static_cast<std::size_t>(config.heads) *
      static_cast<std::size_t>(config.context);
  const std::size_t per_layer =
      6 * hidden + 3 * feed_forward + 2 * attention;
  return static_cast<std::size_t>(kLayerCount) * per_layer +
      hidden + static_cast<std::size_t>(config.vocabulary);
}

inline Workspace create_workspace() {
  Workspace workspace;
  workspace.config = read_config();
  const Config& config = workspace.config;

  const std::size_t parameters = parameter_count(config);
  const std::size_t cache = key_value_element_count(config);
  const std::size_t activations = activation_count(config);
  const std::size_t required_bytes =
      (parameters + cache) * sizeof(__half) +
      activations * sizeof(float) + sizeof(int);
  std::size_t free_bytes = 0;
  std::size_t total_bytes = 0;
  check_cuda(cudaMemGetInfo(&free_bytes, &total_bytes), "cudaMemGetInfo");
  constexpr std::size_t kReserveBytes = 512ull * 1024ull * 1024ull;
  if (required_bytes > free_bytes ||
      free_bytes - required_bytes < kReserveBytes) {
    throw std::runtime_error(
        "Transformer benchmark needs about " +
        std::to_string(required_bytes / (1024ull * 1024ull * 1024ull)) +
        " GiB plus a 0.5 GiB reserve, but only " +
        std::to_string(free_bytes / (1024ull * 1024ull * 1024ull)) +
        " GiB is free");
  }

  workspace.parameters = allocate<__half>(workspace, parameters);
  workspace.vocabulary_weights =
      workspace.parameters +
      static_cast<std::size_t>(kLayerCount) *
          (4ull * config.hidden * config.hidden +
           3ull * config.hidden * config.feed_forward);
  workspace.key_value_cache = allocate<__half>(workspace, cache);
  workspace.activations = allocate<float>(workspace, activations);
  workspace.input = workspace.activations +
      static_cast<std::size_t>(kLayerCount) *
          (6ull * config.hidden + 3ull * config.feed_forward +
           2ull * config.heads * config.context);
  workspace.logits = workspace.input + config.hidden;
  workspace.next_token = allocate<int>(workspace, 1);
  workspace.layers.resize(kLayerCount);

  const std::size_t hidden = static_cast<std::size_t>(config.hidden);
  const std::size_t feed_forward =
      static_cast<std::size_t>(config.feed_forward);
  const std::size_t context = static_cast<std::size_t>(config.context);
  const std::size_t attention =
      static_cast<std::size_t>(config.heads) * context;
  __half* weights = workspace.parameters;
  __half* cache_cursor = workspace.key_value_cache;
  float* activation_cursor = workspace.activations;

  for (Layer& layer : workspace.layers) {
    layer.query_weights = weights;
    weights += hidden * hidden;
    layer.key_weights = weights;
    weights += hidden * hidden;
    layer.value_weights = weights;
    weights += hidden * hidden;
    layer.output_weights = weights;
    weights += hidden * hidden;
    layer.gate_weights = weights;
    weights += feed_forward * hidden;
    layer.up_weights = weights;
    weights += feed_forward * hidden;
    layer.down_weights = weights;
    weights += hidden * feed_forward;

    layer.key_cache = cache_cursor;
    cache_cursor += context * hidden;
    layer.value_cache = cache_cursor;
    cache_cursor += context * hidden;

    layer.query = activation_cursor;
    activation_cursor += hidden;
    layer.context = activation_cursor;
    activation_cursor += hidden;
    layer.attention_output = activation_cursor;
    activation_cursor += hidden;
    layer.attention_norm = activation_cursor;
    activation_cursor += hidden;
    layer.gate = activation_cursor;
    activation_cursor += feed_forward;
    layer.up = activation_cursor;
    activation_cursor += feed_forward;
    layer.swiglu = activation_cursor;
    activation_cursor += feed_forward;
    layer.mlp_output = activation_cursor;
    activation_cursor += hidden;
    layer.output = activation_cursor;
    activation_cursor += hidden;
    layer.scores = activation_cursor;
    activation_cursor += attention;
    layer.probabilities = activation_cursor;
    activation_cursor += attention;
  }

  if (weights != workspace.vocabulary_weights ||
      cache_cursor != workspace.key_value_cache + cache ||
      activation_cursor != workspace.input) {
    throw std::logic_error("Transformer workspace layout is inconsistent");
  }
  constexpr int kInitializationBlocks = 65535;
  constexpr int kInitializationThreads = 256;
  initialize_half_array<<<kInitializationBlocks, kInitializationThreads>>>(
      workspace.parameters, parameters, 17u, 0.01f);
  initialize_half_array<<<kInitializationBlocks, kInitializationThreads>>>(
      workspace.key_value_cache, cache, 91u, 0.1f);
  initialize_float_array<<<1, 256>>>(workspace.input, config.hidden);
  check_cuda(cudaGetLastError(), "launch Transformer initialization");
  check_cuda(cudaDeviceSynchronize(), "synchronize Transformer initialization");

  const double linear_parameters =
      static_cast<double>(parameters) / 1.0e9;
  std::cout << "transformer_config: layers=" << kLayerCount
            << " hidden=" << config.hidden
            << " ffn=" << config.feed_forward
            << " heads=" << config.heads
            << " context=" << config.context
            << " vocab=" << config.vocabulary << '\n'
            << "transformer_linear_parameters_billion: "
            << linear_parameters << '\n'
            << "transformer_parameter_and_kv_memory_gib: "
            << static_cast<double>((parameters + cache) * sizeof(__half)) /
                   (1024.0 * 1024.0 * 1024.0)
            << '\n';
  return workspace;
}

inline void destroy_workspace(Workspace& workspace) {
  for (void* pointer : workspace.allocations) {
    check_cuda(cudaFree(pointer), "cudaFree Transformer workspace");
  }
  workspace.allocations.clear();
}

__device__ inline float warp_sum(float value) {
  for (int offset = 16; offset > 0; offset >>= 1) {
    value += __shfl_down_sync(0xffffffffu, value, offset);
  }
  return value;
}

__global__ void transformer_matvec(const __half* weights,
                                   const float* input,
                                   float* output,
                                   int output_size,
                                   int input_size) {
  const int lane = threadIdx.x & 31;
  const int warp = threadIdx.x >> 5;
  const int row = blockIdx.x * 8 + warp;
  if (row >= output_size) return;

  float value = 0.0f;
  const std::size_t row_offset =
      static_cast<std::size_t>(row) * input_size;
  for (int column = lane; column < input_size; column += 32) {
    value += __half2float(weights[row_offset + column]) * input[column];
  }
  value = warp_sum(value);
  if (lane == 0) output[row] = value;
}

__global__ void transformer_matvec_to_cache(
    const __half* weights,
    const float* input,
    __half* cache,
    int output_size,
    int input_size,
    int cache_position) {
  const int lane = threadIdx.x & 31;
  const int warp = threadIdx.x >> 5;
  const int row = blockIdx.x * 8 + warp;
  if (row >= output_size) return;

  float value = 0.0f;
  const std::size_t row_offset =
      static_cast<std::size_t>(row) * input_size;
  for (int column = lane; column < input_size; column += 32) {
    value += __half2float(weights[row_offset + column]) * input[column];
  }
  value = warp_sum(value);
  if (lane == 0) {
    cache[static_cast<std::size_t>(cache_position) * output_size + row] =
        __float2half(value);
  }
}

__global__ void transformer_apply_rope(float* query,
                                       __half* key_cache,
                                       int hidden,
                                       int heads,
                                       int context_position) {
  const int head_dimension = hidden / heads;
  const int pair_count = hidden / 2;
  for (int pair = blockIdx.x * blockDim.x + threadIdx.x;
       pair < pair_count;
       pair += blockDim.x * gridDim.x) {
    const int head = pair / (head_dimension / 2);
    const int pair_in_head = pair % (head_dimension / 2);
    const int index = head * head_dimension + pair_in_head * 2;
    const float exponent =
        -2.0f * static_cast<float>(pair_in_head) /
        static_cast<float>(head_dimension) * 9.210340371976184f;
    const float angle = context_position * __expf(exponent);
    float sine = 0.0f;
    float cosine = 0.0f;
    __sincosf(angle, &sine, &cosine);

    const float q0 = query[index];
    const float q1 = query[index + 1];
    query[index] = q0 * cosine - q1 * sine;
    query[index + 1] = q0 * sine + q1 * cosine;

    const std::size_t cache_index =
        static_cast<std::size_t>(context_position) * hidden + index;
    const float k0 = __half2float(key_cache[cache_index]);
    const float k1 = __half2float(key_cache[cache_index + 1]);
    key_cache[cache_index] = __float2half(k0 * cosine - k1 * sine);
    key_cache[cache_index + 1] =
        __float2half(k0 * sine + k1 * cosine);
  }
}

__global__ void transformer_attention_scores(
    const float* query,
    const __half* key_cache,
    float* scores,
    int hidden,
    int heads,
    int head_dimension,
    int context) {
  constexpr int kWarpsPerBlock = 8;
  const int tiles_per_head = (context + kWarpsPerBlock - 1) /
      kWarpsPerBlock;
  const int head = blockIdx.x / tiles_per_head;
  const int tile = blockIdx.x % tiles_per_head;
  const int warp = threadIdx.x >> 5;
  const int lane = threadIdx.x & 31;
  const int position = tile * kWarpsPerBlock + warp;
  if (position >= context) return;

  float value = 0.0f;
  const int head_offset = head * head_dimension;
  const std::size_t key_offset =
      static_cast<std::size_t>(position) * hidden + head_offset;
  for (int dimension = lane; dimension < head_dimension; dimension += 32) {
    value += query[head_offset + dimension] *
        __half2float(key_cache[key_offset + dimension]);
  }
  value = warp_sum(value);
  if (lane == 0) {
    scores[head * context + position] =
        value * rsqrtf(static_cast<float>(head_dimension));
  }
}

__global__ void transformer_softmax(const float* scores,
                                    float* probabilities,
                                    int context) {
  __shared__ float reduction[256];
  const int head = blockIdx.x;
  const int thread = threadIdx.x;
  const float* head_scores =
      scores + static_cast<std::size_t>(head) * context;
  float* head_probabilities =
      probabilities + static_cast<std::size_t>(head) * context;

  float local_max = -3.402823466e+38F;
  for (int index = thread; index < context; index += blockDim.x) {
    local_max = fmaxf(local_max, head_scores[index]);
  }
  reduction[thread] = local_max;
  __syncthreads();
  for (int offset = blockDim.x / 2; offset > 0; offset >>= 1) {
    if (thread < offset) {
      reduction[thread] = fmaxf(reduction[thread], reduction[thread + offset]);
    }
    __syncthreads();
  }
  const float max_value = reduction[0];

  float local_sum = 0.0f;
  for (int index = thread; index < context; index += blockDim.x) {
    const float value = __expf(head_scores[index] - max_value);
    head_probabilities[index] = value;
    local_sum += value;
  }
  reduction[thread] = local_sum;
  __syncthreads();
  for (int offset = blockDim.x / 2; offset > 0; offset >>= 1) {
    if (thread < offset) {
      reduction[thread] += reduction[thread + offset];
    }
    __syncthreads();
  }
  const float inverse_sum = 1.0f / reduction[0];
  for (int index = thread; index < context; index += blockDim.x) {
    head_probabilities[index] *= inverse_sum;
  }
}

__global__ void transformer_attention_context(
    const float* probabilities,
    const __half* value_cache,
    float* context_output,
    int hidden,
    int head_dimension,
    int context) {
  const int head = blockIdx.x;
  const int dimension = threadIdx.x;
  if (dimension >= head_dimension) return;

  float value = 0.0f;
  const float* head_probabilities =
      probabilities + static_cast<std::size_t>(head) * context;
  const int hidden_offset = head * head_dimension + dimension;
  for (int position = 0; position < context; ++position) {
    value += head_probabilities[position] *
        __half2float(value_cache[
            static_cast<std::size_t>(position) * hidden + hidden_offset]);
  }
  context_output[hidden_offset] = value;
}

__global__ void transformer_residual_rmsnorm(const float* input,
                                             const float* residual,
                                             float* output,
                                             int hidden) {
  __shared__ float reduction[256];
  const int thread = threadIdx.x;
  float local_sum = 0.0f;
  for (int index = thread; index < hidden; index += blockDim.x) {
    const float value = input[index] + residual[index];
    local_sum += value * value;
  }
  reduction[thread] = local_sum;
  __syncthreads();
  for (int offset = blockDim.x / 2; offset > 0; offset >>= 1) {
    if (thread < offset) {
      reduction[thread] += reduction[thread + offset];
    }
    __syncthreads();
  }
  const float scale = rsqrtf(reduction[0] / hidden + 1.0e-5f);
  for (int index = thread; index < hidden; index += blockDim.x) {
    output[index] = (input[index] + residual[index]) * scale;
  }
}

__global__ void transformer_swiglu(const float* gate,
                                   const float* up,
                                   float* output,
                                   int count) {
  for (int index = blockIdx.x * blockDim.x + threadIdx.x;
       index < count;
       index += blockDim.x * gridDim.x) {
    const float value = gate[index];
    output[index] = (value / (1.0f + __expf(-value))) * up[index];
  }
}

__global__ void transformer_argmax(const float* logits,
                                   int* token,
                                   int vocabulary) {
  if (blockIdx.x == 0 && threadIdx.x == 0) {
    int best_index = 0;
    float best_value = logits[0];
    for (int index = 1; index < vocabulary; ++index) {
      if (logits[index] > best_value) {
        best_value = logits[index];
        best_index = index;
      }
    }
    *token = best_index;
  }
}

inline float* layer_input(Workspace& workspace, int layer_index) {
  return layer_index == 0
      ? workspace.input
      : workspace.layers[layer_index - 1].output;
}

inline void launch(int task_id, Workspace& workspace, cudaStream_t stream) {
  const Config& config = workspace.config;
  if (task_id < 0 || task_id >= kTaskCount) {
    throw std::out_of_range("Transformer task id is out of range");
  }
  if (task_id == kVocabularyProjectionTask) {
    const int blocks = (config.vocabulary + 7) / 8;
    transformer_matvec<<<blocks, 256, 0, stream>>>(
        workspace.vocabulary_weights,
        workspace.layers.back().output,
        workspace.logits,
        config.vocabulary,
        config.hidden);
  } else if (task_id == kArgmaxTask) {
    transformer_argmax<<<1, 1, 0, stream>>>(
        workspace.logits, workspace.next_token, config.vocabulary);
  } else {
    const int layer_index = task_id / kTasksPerLayer;
    const int operation = task_id % kTasksPerLayer;
    Layer& layer = workspace.layers.at(static_cast<std::size_t>(layer_index));
    float* const input = layer_input(workspace, layer_index);
    const int projection_blocks = (config.hidden + 7) / 8;
    const int feed_forward_blocks = (config.feed_forward + 7) / 8;
    const int cache_position = config.context - 1;

    switch (operation) {
      case 0:
        transformer_matvec<<<projection_blocks, 256, 0, stream>>>(
            layer.query_weights, input, layer.query, config.hidden,
            config.hidden);
        break;
      case 1:
        transformer_matvec_to_cache<<<projection_blocks, 256, 0, stream>>>(
            layer.key_weights, input, layer.key_cache, config.hidden,
            config.hidden, cache_position);
        break;
      case 2:
        transformer_matvec_to_cache<<<projection_blocks, 256, 0, stream>>>(
            layer.value_weights, input, layer.value_cache, config.hidden,
            config.hidden, cache_position);
        break;
      case 3: {
        constexpr int kThreads = 256;
        const int blocks = (config.hidden / 2 + kThreads - 1) / kThreads;
        transformer_apply_rope<<<blocks, kThreads, 0, stream>>>(
            layer.query, layer.key_cache, config.hidden, config.heads,
            cache_position);
        break;
      }
      case 4: {
        constexpr int kWarpsPerBlock = 8;
        const int tiles = (config.context + kWarpsPerBlock - 1) /
            kWarpsPerBlock;
        transformer_attention_scores<<<config.heads * tiles, 256, 0, stream>>>(
            layer.query, layer.key_cache, layer.scores, config.hidden,
            config.heads, kHeadDimension, config.context);
        break;
      }
      case 5:
        transformer_softmax<<<config.heads, 256, 0, stream>>>(
            layer.scores, layer.probabilities, config.context);
        break;
      case 6:
        transformer_attention_context<<<config.heads, kHeadDimension, 0, stream>>>(
            layer.probabilities, layer.value_cache, layer.context,
            config.hidden, kHeadDimension, config.context);
        break;
      case 7:
        transformer_matvec<<<projection_blocks, 256, 0, stream>>>(
            layer.output_weights, layer.context, layer.attention_output,
            config.hidden, config.hidden);
        break;
      case 8:
        transformer_residual_rmsnorm<<<1, 256, 0, stream>>>(
            input, layer.attention_output, layer.attention_norm,
            config.hidden);
        break;
      case 9:
        transformer_matvec<<<feed_forward_blocks, 256, 0, stream>>>(
            layer.gate_weights, layer.attention_norm, layer.gate,
            config.feed_forward, config.hidden);
        break;
      case 10:
        transformer_matvec<<<feed_forward_blocks, 256, 0, stream>>>(
            layer.up_weights, layer.attention_norm, layer.up,
            config.feed_forward, config.hidden);
        break;
      case 11: {
        constexpr int kThreads = 256;
        const int blocks = (config.feed_forward + kThreads - 1) / kThreads;
        transformer_swiglu<<<blocks, kThreads, 0, stream>>>(
            layer.gate, layer.up, layer.swiglu, config.feed_forward);
        break;
      }
      case 12:
        transformer_matvec<<<projection_blocks, 256, 0, stream>>>(
            layer.down_weights, layer.swiglu, layer.mlp_output,
            config.hidden, config.feed_forward);
        break;
      case 13:
        transformer_residual_rmsnorm<<<1, 256, 0, stream>>>(
            input, layer.mlp_output, layer.output, config.hidden);
        break;
      default:
        throw std::logic_error("unknown Transformer layer operation");
    }
  }
  check_cuda(cudaGetLastError(), "launch Transformer task");
}

inline void run_sequential_reference(Workspace& workspace,
                                     cudaStream_t stream) {
  for (int task_id = 0; task_id < kTaskCount; ++task_id) {
    launch(task_id, workspace, stream);
  }
}

}  // namespace stg::kesco::transformer_decode
