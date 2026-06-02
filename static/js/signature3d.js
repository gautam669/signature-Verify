(function() {
    let scene, camera, renderer, controls, points;
    const container = document.getElementById('3d-view');
    const view3dBtn = document.getElementById('view3dBtn');
    const enterVRBtn = document.getElementById('enterVRBtn');
    const exitVRBtn = document.getElementById('exitVRBtn');
    const vrContainer = document.getElementById('vr-container');
    const signaturePad = document.getElementById('signature-pad');
    const vrSignatureRoot = document.getElementById('vr-signature-root');

    function initThree() {
        scene = new THREE.Scene();
        scene.background = new THREE.Color(0x0a0a0a);

        const width = container.clientWidth;
        const height = container.clientHeight;

        camera = new THREE.PerspectiveCamera(75, width / height, 0.1, 1000);
        camera.position.z = 150;

        renderer = new THREE.WebGLRenderer({ antialias: true });
        renderer.setSize(width, height);
        container.appendChild(renderer.domElement);

        controls = new THREE.OrbitControls(camera, renderer.domElement);
        controls.enableDamping = true;

        const ambientLight = new THREE.AmbientLight(0xffffff, 0.5);
        scene.add(ambientLight);

        animate();
    }

    function animate() {
        requestAnimationFrame(animate);
        if (controls) controls.update();
        if (renderer && scene && camera) renderer.render(scene, camera);
    }

    function generateSignaturePoints() {
        const ctx = signaturePad.getContext('2d');
        const width = signaturePad.width;
        const height = signaturePad.height;
        const imgData = ctx.getImageData(0, 0, width, height).data;

        const positions = [];
        const colors = [];
        const skip = 2; // Performance optimization

        for (let y = 0; y < height; y += skip) {
            for (let x = 0; x < width; x += skip) {
                const idx = (y * width + x) * 4;
                const r = imgData[idx];
                const g = imgData[idx + 1];
                const b = imgData[idx + 2];
                const a = imgData[idx + 3];

                // If pixel is not white (intensity-based threshold)
                // Assuming white background (255,255,255)
                const isNotWhite = (r < 250 || g < 250 || b < 250) && a > 20;

                if (isNotWhite) {
                    // Normalize coordinates (centered)
                    const posX = x - width / 2;
                    const posY = -(y - height / 2);
                    
                    // Intensity-based depth (darker = higher Z)
                    const pixelIntensity = (255 - (r + g + b) / 3) / 255;
                    const posZ = pixelIntensity * 60; // Increased Z Scale for visible depth

                    positions.push(posX, posY, posZ);

                    // Color gradient based on depth (Deep Blue to Neon Cyan)
                    // This creates a "mapped" look
                    const colR = 0.2 + pixelIntensity * 0.3;
                    const colG = 0.3 + pixelIntensity * 0.7;
                    const colB = 1.0; 
                    colors.push(colR, colG, colB);
                }
            }
        }

        return { positions, colors };
    }

    function update3DView() {
        if (!scene) initThree();
        
        if (points) scene.remove(points);

        const { positions, colors } = generateSignaturePoints();
        if (positions.length === 0) return;

        const geometry = new THREE.BufferGeometry();
        geometry.setAttribute('position', new THREE.Float32BufferAttribute(positions, 3));
        geometry.setAttribute('color', new THREE.Float32BufferAttribute(colors, 3));

        const material = new THREE.PointsMaterial({
            size: 2.0,
            vertexColors: true,
            transparent: true,
            opacity: 0.9,
            sizeAttenuation: true
        });

        points = new THREE.Points(geometry, material);
        scene.add(points);
        
        container.style.display = 'block';
    }

    function updateVRView() {
        // Clear old VR signature
        while (vrSignatureRoot.firstChild) {
            vrSignatureRoot.removeChild(vrSignatureRoot.firstChild);
        }

        const { positions, colors } = generateSignaturePoints();
        if (positions.length === 0) return;

        // Create a buffer for points in A-Frame
        const pointEntity = document.createElement('a-entity');
        
        // We use a custom geometry for A-Frame or just individual small spheres for simpler VR view
        // For performance in VR, spheres are heavy, so let's try a dense point cloud shader or points
        // Simplified VR: Use a smaller subset of points as cubes/spheres
        const skipVR = 4; // Higher skip for VR performance
        const scale = 0.02; // A-Frame units are meters

        for (let i = 0; i < positions.length; i += (3 * skipVR)) {
            const x = positions[i] * scale;
            const y = positions[i+1] * scale;
            const z = positions[i+2] * scale;
            const r = Math.floor(colors[i] * 255);
            const g = Math.floor(colors[i+1] * 255);
            const b = Math.floor(colors[i+2] * 255);

            const sphere = document.createElement('a-box');
            sphere.setAttribute('position', `${x} ${y} ${z}`);
            sphere.setAttribute('width', '0.04');
            sphere.setAttribute('height', '0.04');
            sphere.setAttribute('depth', '0.04');
            sphere.setAttribute('color', `rgb(${r},${g},${b})`);
            vrSignatureRoot.appendChild(sphere);
        }

        vrContainer.style.display = 'block';
    }

    view3dBtn.addEventListener('click', () => {
        vrContainer.style.display = 'none';
        update3DView();
        container.scrollIntoView({ behavior: 'smooth' });
    });

    enterVRBtn.addEventListener('click', () => {
        container.style.display = 'none';
        updateVRView();
        vrContainer.scrollIntoView({ behavior: 'smooth' });
    });

    exitVRBtn.addEventListener('click', () => {
        vrContainer.style.display = 'none';
    });

    // Resize handler for Three.js
    window.addEventListener('resize', () => {
        if (!renderer) return;
        const width = container.clientWidth;
        const height = container.clientHeight;
        renderer.setSize(width, height);
        camera.aspect = width / height;
        camera.updateProjectionMatrix();
    });

})();
