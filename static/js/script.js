document.addEventListener('DOMContentLoaded', () => {

    // Theme Toggle Logic
    const themeToggleBtn = document.getElementById('themeToggle');
    if (themeToggleBtn) {
        // Initial setup based on current theme (from head script)
        const currentTheme = document.documentElement.getAttribute('data-theme') || 'light';
        themeToggleBtn.textContent = currentTheme === 'dark' ? '☀️' : '🌙';

        themeToggleBtn.addEventListener('click', () => {
            const isDark = document.documentElement.getAttribute('data-theme') === 'dark';
            
            if (isDark) {
                document.documentElement.removeAttribute('data-theme');
                localStorage.setItem('theme', 'light');
                themeToggleBtn.textContent = '🌙';
            } else {
                document.documentElement.setAttribute('data-theme', 'dark');
                localStorage.setItem('theme', 'dark');
                themeToggleBtn.textContent = '☀️';
            }
        });
    }
    
    // Drag and Drop Logic
    document.querySelectorAll(".drop-zone__input").forEach((inputElement) => {
        const dropZoneElement = inputElement.closest(".drop-zone");

        // Drag events
        dropZoneElement.addEventListener("dragover", (e) => {
            e.preventDefault();
            dropZoneElement.classList.add("drop-zone--over");
        });

        ["dragleave", "dragend"].forEach((type) => {
            dropZoneElement.addEventListener(type, (e) => {
                dropZoneElement.classList.remove("drop-zone--over");
            });
        });

        dropZoneElement.addEventListener("drop", (e) => {
            e.preventDefault();
            dropZoneElement.classList.remove("drop-zone--over");

            if (e.dataTransfer.files.length) {
                // Assign dragged files to input
                inputElement.files = e.dataTransfer.files;
                
                // Update text prompt
                updatePrompt(dropZoneElement, inputElement.files);
                
                // Show previews if it's the dashboard ref upload
                const previewArea = document.getElementById('previewArea');
                if(previewArea && inputElement.id === 'refImagesInput') {
                    showPreviews(inputElement.files, previewArea);
                }
            }
        });

        // Click to browse events
        inputElement.addEventListener("change", (e) => {
            if (inputElement.files.length) {
                updatePrompt(dropZoneElement, inputElement.files);
                
                const previewArea = document.getElementById('previewArea');
                if(previewArea && inputElement.id === 'refImagesInput') {
                    showPreviews(inputElement.files, previewArea);
                }
            }
        });
    });

    function updatePrompt(dropZoneElement, files) {
        const promptElement = dropZoneElement.querySelector(".drop-zone__prompt");
        if(files.length === 1) {
            promptElement.textContent = files[0].name;
        } else {
            promptElement.textContent = `${files.length} files selected`;
        }
    }

    function showPreviews(files, previewArea) {
        previewArea.innerHTML = ''; // basic clear
        Array.from(files).forEach((file) => {
            if (file.type.startsWith("image/")) {
                const reader = new FileReader();

                reader.readAsDataURL(file);
                reader.onload = () => {
                    // Create container
                    const container = document.createElement("div");
                    container.classList.add("preview-img-container");
                    
                    // Create img
                    const img = document.createElement("img");
                    img.src = reader.result;
                    
                    container.appendChild(img);
                    previewArea.appendChild(container);
                };
            }
        });
    }

});
