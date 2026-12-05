import {
  OpenAICompatibleChatLanguageModel,
  OpenAICompatibleEmbeddingModel,
} from '@ai-sdk/openai-compatible';
import {
  type EmbeddingModelV4,
  type LanguageModelV4,
  LoadAPIKeyError,
  NoSuchModelError,
  type ProviderV4,
} from '@ai-sdk/provider';
import {
  type FetchFunction,
  loadApiKey,
  loadOptionalSetting,
  withoutTrailingSlash,
  withUserAgentSuffix,
} from '@ai-sdk/provider-utils';
import { VERSION } from './version.js';

export const DEFAULT_API_URL = 'https://apidly.com';

export interface ApidlyProviderSettings {
  /** Apidly API key, sent as a bearer token. Defaults to the `APIDLY_API_KEY` environment variable. */
  apiKey?: string;
  /** Default endpoint id for models created without one. Defaults to `APIDLY_ENDPOINT_ID`. */
  endpointId?: string;
  /** Origin of the Apidly API. Defaults to `APIDLY_API_URL` or `https://apidly.com`. */
  apiUrl?: string;
  /** Full OpenAI-compatible base URL. When set, `apiUrl` and `endpointId` are not used. */
  baseURL?: string;
  /** Extra headers for every request. */
  headers?: Record<string, string>;
  /** Custom fetch implementation, e.g. for testing or a proxy. */
  fetch?: FetchFunction;
}

export interface ApidlyModelOptions {
  /** The endpoint that serves this model. Overrides the provider's `endpointId`. */
  endpointId?: string;
}

export interface ApidlyProvider extends ProviderV4 {
  /** A chat model served on an Apidly endpoint. `modelId` is the name the endpoint serves. */
  (modelId: string, options?: ApidlyModelOptions): LanguageModelV4;
  chatModel(modelId: string, options?: ApidlyModelOptions): LanguageModelV4;
  languageModel(modelId: string, options?: ApidlyModelOptions): LanguageModelV4;
  /** An embedding model served on an Apidly endpoint (for example vLLM with an embedding model). */
  embeddingModel(modelId: string, options?: ApidlyModelOptions): EmbeddingModelV4;
}

const ENDPOINT_ID = /^[A-Za-z0-9_-]+$/;

/** The origin of the Apidly API, without a trailing slash or `/api/v1`. */
export function resolveApiUrl(apiUrl?: string): string {
  let url =
    withoutTrailingSlash(
      loadOptionalSetting({ settingValue: apiUrl, environmentVariableName: 'APIDLY_API_URL' }),
    ) ?? DEFAULT_API_URL;
  if (url.endsWith('/api/v1')) url = url.slice(0, -'/api/v1'.length);
  return url;
}

/** The Apidly API key from the argument or `APIDLY_API_KEY`; an empty value counts as missing. */
export function loadApidlyApiKey(apiKey?: string): string {
  const key = loadApiKey({
    apiKey: apiKey || process.env.APIDLY_API_KEY || undefined,
    environmentVariableName: 'APIDLY_API_KEY',
    description: 'Apidly',
  });
  if (!key) throw new LoadAPIKeyError({ message: 'Apidly API key is missing. Pass it as apiKey or set APIDLY_API_KEY.' });
  return key;
}

/** The OpenAI-compatible base URL of an Apidly endpoint. */
export function endpointBaseURL(endpointId: string, apiUrl?: string): string {
  if (!ENDPOINT_ID.test(endpointId)) {
    throw new Error(`Invalid Apidly endpoint id: ${JSON.stringify(endpointId)}`);
  }
  return `${resolveApiUrl(apiUrl)}/api/v1/endpoints/${endpointId}/openai/v1`;
}

export function createApidly(options: ApidlyProviderSettings = {}): ApidlyProvider {
  const baseURLFor = (modelOptions?: ApidlyModelOptions): string => {
    if (options.baseURL) return withoutTrailingSlash(options.baseURL) as string;
    const endpointId =
      modelOptions?.endpointId ??
      loadOptionalSetting({ settingValue: options.endpointId, environmentVariableName: 'APIDLY_ENDPOINT_ID' });
    if (!endpointId) {
      throw new Error(
        'Apidly: no endpoint id. Pass { endpointId } to createApidly or to the model, or set APIDLY_ENDPOINT_ID.',
      );
    }
    return endpointBaseURL(endpointId, options.apiUrl);
  };

  const getHeaders = () =>
    withUserAgentSuffix(
      { Authorization: `Bearer ${loadApidlyApiKey(options.apiKey)}`, ...options.headers },
      `ai-sdk/apidly/${VERSION}`,
    );

  const createChatModel = (modelId: string, modelOptions?: ApidlyModelOptions) => {
    const baseURL = baseURLFor(modelOptions);
    return new OpenAICompatibleChatLanguageModel(modelId, {
      provider: 'apidly.chat',
      url: ({ path }) => `${baseURL}${path}`,
      headers: getHeaders,
      fetch: options.fetch,
      includeUsage: true,
      supportsStructuredOutputs: true,
    });
  };

  const createEmbeddingModel = (modelId: string, modelOptions?: ApidlyModelOptions) => {
    const baseURL = baseURLFor(modelOptions);
    return new OpenAICompatibleEmbeddingModel(modelId, {
      provider: 'apidly.embedding',
      url: ({ path }) => `${baseURL}${path}`,
      headers: getHeaders,
      fetch: options.fetch,
    });
  };

  const provider = function (modelId: string, modelOptions?: ApidlyModelOptions) {
    if (new.target) {
      throw new Error('The Apidly model function cannot be called with the new keyword.');
    }
    return createChatModel(modelId, modelOptions);
  } as unknown as ApidlyProvider;

  (provider as { specificationVersion: 'v4' }).specificationVersion = 'v4';
  provider.chatModel = createChatModel;
  provider.languageModel = createChatModel;
  provider.embeddingModel = createEmbeddingModel;
  provider.imageModel = (modelId: string) => {
    throw new NoSuchModelError({ modelId, modelType: 'imageModel' });
  };
  return provider;
}

/** Default provider instance. Reads `APIDLY_API_KEY`, `APIDLY_ENDPOINT_ID` and `APIDLY_API_URL`. */
export const apidly = createApidly();
