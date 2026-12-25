function writeGlb(dstPath, meshes, materials, imagesPng, options)
%writeGlb Assemble and write a binary glTF 2.0 (.glb) file in pure MATLAB.
%
%   writeGlb(dstPath, meshes, materials, imagesPng) writes a glTF 2.0 binary
%   file without external dependencies.
%
%   Inputs:
%       dstPath   - Output .glb path.
%       meshes    - Cell array of mesh structs with fields:
%                     .name      (string/char)
%                     .position  ([N x 3] numeric)
%                     .normal    ([N x 3] numeric, optional)
%                     .texcoord0 ([N x 2] numeric, optional)
%                     .color0    ([N x 4] uint8 RGBA, optional)
%                     .indices   ([K x 1] uint32 0-based indices, optional)
%                     .material  (0-based integer material index)
%                     .mode      (glTF primitive mode: 0=POINTS, 1=LINES, 4=TRIANGLES)
%                     .quantize  (logical, optional; uses KHR_mesh_quantization int16 POSITION)
%       materials - Cell array of glTF material structs.
%       imagesPng - Cell array of uint8 column vectors (raw PNG file bytes).
%
%   Name-Value Arguments:
%       ExtensionsUsed - String array of glTF extensionsUsed (default: string.empty).
%       Generator      - Asset generator string (default: "NanoTRAACES-ASSTEROID-MATLAB-glTF").

    arguments
        dstPath (1,1) string
        meshes cell
        materials cell
        imagesPng cell = {}
        options.ExtensionsUsed string = string.empty(1, 0)
        options.ExtensionsRequired string = string.empty(1, 0)
        options.Generator (1,1) string = "NanoTRAACES-ASSTEROID-MATLAB-glTF"
    end

    binChunks = {};
    binLen = uint32(0);
    bufferViews = {};
    accessors = {};
    glImages = {};
    glTextures = {};
    glMeshes = {};
    glNodes = {};

    function bvIdx = appendBytes(rawU8, target)
        rawU8 = uint8(rawU8(:));
        remBytes = mod(binLen, uint32(4));
        if remBytes ~= 0
            padLen = uint32(4) - remBytes;
            binChunks{end+1} = zeros(padLen, 1, "uint8"); %#ok<AGROW>
            binLen = binLen + padLen;
        end
        off = binLen;
        nBytes = uint32(numel(rawU8));
        binChunks{end+1} = rawU8; %#ok<AGROW>
        binLen = binLen + nBytes;

        bv = struct("buffer", uint32(0), "byteOffset", uint32(off), "byteLength", uint32(nBytes));
        if nargin >= 2 && ~isempty(target)
            bv.target = uint32(target);
        end
        bufferViews{end+1} = bv; %#ok<AGROW>
        bvIdx = uint32(numel(bufferViews) - 1);
    end

    % 1. Pack embedded PNG images + textures
    for k = 1:numel(imagesPng)
        bvIdx = appendBytes(imagesPng{k}, []);
        imgIdx = uint32(numel(glImages));
        glImages{end+1} = struct("bufferView", bvIdx, "mimeType", "image/png"); %#ok<AGROW>
        glTextures{end+1} = struct("source", imgIdx, "sampler", uint32(0)); %#ok<AGROW>
    end

    % 2. Pack mesh attributes, accessors, and nodes
    for k = 1:numel(meshes)
        spec = meshes{k};
        attrs = struct();
        nodeExtras = struct();

        pos = double(spec.position);
        doQuantize = isfield(spec, "quantize") && logical(spec.quantize);
        if doQuantize
            pMin = min(pos, [], 1);
            pMax = max(pos, [], 1);
            ctr = 0.5 * (pMin + pMax);
            halfSpan = max(0.5 * (pMax - pMin), 1e-6);
            qNorm = ((pos - ctr) ./ halfSpan) * 32767.0;
            qI16 = int16(max(-32767, min(32767, round(qNorm))));
            % Pad VEC3 int16 (6 bytes) -> 8 bytes per vertex (4-byte aligned byteStride)
            qPad = [qI16, zeros(size(qI16, 1), 1, "int16")];
            rawPos = typecast(reshape(qPad.', [], 1), "uint8");
            bvPos = appendBytes(rawPos, 34962); % ARRAY_BUFFER
            bufferViews{double(bvPos) + 1}.byteStride = uint32(8);
            accPos = struct( ...
                "bufferView", bvPos, ...
                "componentType", uint32(5122), ...
                "normalized", true, ...
                "count", uint32(size(qI16, 1)), ...
                "type", "VEC3", ...
                "min", double(min(qI16, [], 1)), ...
                "max", double(max(qI16, [], 1)));
            nodeExtras.translation = double(ctr);
            nodeExtras.scale = double(halfSpan);
        else
            posS = single(pos);
            rawPos = typecast(reshape(posS.', [], 1), "uint8");
            bvPos = appendBytes(rawPos, 34962);
            accPos = struct( ...
                "bufferView", bvPos, ...
                "componentType", uint32(5126), ...
                "count", uint32(size(posS, 1)), ...
                "type", "VEC3", ...
                "min", double(min(posS, [], 1)), ...
                "max", double(max(posS, [], 1)));
        end
        accessors{end+1} = accPos; %#ok<AGROW>
        attrs.POSITION = uint32(numel(accessors) - 1);

        if isfield(spec, "normal") && ~isempty(spec.normal)
            nrmS = single(spec.normal);
            bvNrm = appendBytes(typecast(reshape(nrmS.', [], 1), "uint8"), 34962);
            accessors{end+1} = struct( ...
                "bufferView", bvNrm, ...
                "componentType", uint32(5126), ...
                "count", uint32(size(nrmS, 1)), ...
                "type", "VEC3"); %#ok<AGROW>
            attrs.NORMAL = uint32(numel(accessors) - 1);
        end

        if isfield(spec, "texcoord0") && ~isempty(spec.texcoord0)
            uvS = single(spec.texcoord0);
            bvUv = appendBytes(typecast(reshape(uvS.', [], 1), "uint8"), 34962);
            accessors{end+1} = struct( ...
                "bufferView", bvUv, ...
                "componentType", uint32(5126), ...
                "count", uint32(size(uvS, 1)), ...
                "type", "VEC2"); %#ok<AGROW>
            attrs.TEXCOORD_0 = uint32(numel(accessors) - 1);
        end

        if isfield(spec, "color0") && ~isempty(spec.color0)
            colU8 = uint8(spec.color0);
            bvCol = appendBytes(reshape(colU8.', [], 1), 34962);
            accessors{end+1} = struct( ...
                "bufferView", bvCol, ...
                "componentType", uint32(5121), ...
                "normalized", true, ...
                "count", uint32(size(colU8, 1)), ...
                "type", "VEC4"); %#ok<AGROW>
            attrs.COLOR_0 = uint32(numel(accessors) - 1);
        end

        modeVal = uint32(4);
        if isfield(spec, "mode") && ~isempty(spec.mode)
            modeVal = uint32(spec.mode);
        end
        prim = struct("attributes", attrs, "material", uint32(spec.material), "mode", modeVal);

        if isfield(spec, "indices") && ~isempty(spec.indices)
            idxU32 = uint32(spec.indices(:));
            bvIdx = appendBytes(typecast(idxU32, "uint8"), 34963); % ELEMENT_ARRAY_BUFFER
            accessors{end+1} = struct( ...
                "bufferView", bvIdx, ...
                "componentType", uint32(5125), ...
                "count", uint32(numel(idxU32)), ...
                "type", "SCALAR"); %#ok<AGROW>
            prim.indices = uint32(numel(accessors) - 1);
        end

        mIdx = uint32(numel(glMeshes));
        meshName = string(spec.name);
        glMeshes{end+1} = struct("name", meshName, "primitives", {{prim}}); %#ok<AGROW>

        nd = struct("name", meshName, "mesh", mIdx);
        if isfield(nodeExtras, "translation")
            nd.translation = nodeExtras.translation;
            nd.scale = nodeExtras.scale;
        end
        glNodes{end+1} = nd; %#ok<AGROW>
    end

    % Pad BIN chunk to 4-byte boundary
    remBin = mod(binLen, uint32(4));
    if remBin ~= 0
        padLen = uint32(4) - remBin;
        binChunks{end+1} = zeros(padLen, 1, "uint8");
        binLen = binLen + padLen;
    end
    binBytes = vertcat(binChunks{:});

    % 3. Build glTF JSON root (use cell arrays for all JSON arrays so 1-elem lists stay arrays)
    nodeIds = num2cell(uint32(0:(numel(glNodes) - 1)));
    gltf = struct( ...
        "asset", struct("version", "2.0", "generator", options.Generator), ...
        "scene", uint32(0), ...
        "scenes", {{struct("nodes", {nodeIds})}}, ...
        "nodes", {glNodes}, ...
        "meshes", {glMeshes}, ...
        "materials", {materials}, ...
        "accessors", {accessors}, ...
        "bufferViews", {bufferViews}, ...
        "buffers", {{struct("byteLength", uint32(binLen))}});

    if ~isempty(glImages)
        gltf.images = glImages;
        gltf.textures = glTextures;
        gltf.samplers = {struct("magFilter", uint32(9729), "minFilter", uint32(9729), "wrapS", uint32(33071), "wrapT", uint32(33071))};
    end

    exts = unique(options.ExtensionsUsed(strlength(options.ExtensionsUsed) > 0));
    if ~isempty(exts)
        gltf.extensionsUsed = cellstr(exts);
    end
    extsReq = options.ExtensionsRequired(strlength(options.ExtensionsRequired) > 0);
    if any(exts == "KHR_mesh_quantization")
        extsReq = [extsReq, "KHR_mesh_quantization"];
    end
    extsReq = unique(extsReq);
    if ~isempty(extsReq)
        gltf.extensionsRequired = cellstr(extsReq);
    end

    jsonStr = jsonencode(gltf);
    jsonBytes = unicode2native(jsonStr, "UTF-8");
    jsonBytes = uint8(jsonBytes(:));
    remJson = mod(numel(jsonBytes), 4);
    if remJson ~= 0
        jsonBytes = [jsonBytes; repmat(uint8(32), 4 - remJson, 1)]; % space pad
    end

    % 4. Write GLB header + JSON chunk + BIN chunk
    outDir = fileparts(dstPath);
    if strlength(outDir) > 0 && ~isfolder(outDir)
        mkdir(outDir);
    end
    totalLen = uint32(12 + 8 + numel(jsonBytes) + 8 + numel(binBytes));
    fid = fopen(dstPath, "wb");
    if fid < 0
        error("writeGlb:IOError", "Cannot open %s for writing.", dstPath);
    end
    cleanupObj = onCleanup(@() fclose(fid));

    fwrite(fid, uint8('glTF'), "uint8");
    fwrite(fid, uint32(2), "uint32");
    fwrite(fid, totalLen, "uint32");

    fwrite(fid, uint32(numel(jsonBytes)), "uint32");
    fwrite(fid, uint8('JSON'), "uint8");
    fwrite(fid, jsonBytes, "uint8");

    fwrite(fid, uint32(numel(binBytes)), "uint32");
    fwrite(fid, [uint8('BIN'), uint8(0)], "uint8");
    fwrite(fid, binBytes, "uint8");
end
